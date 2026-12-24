"""A small EPUB typesetter. Reads the chapters in order and sets them on the reader's own grid."""
import io
import posixpath
import re
import xml.etree.ElementTree as ET
import zipfile
from html.parser import HTMLParser
from urllib.parse import unquote

from PIL import Image, ImageDraw

from .type import GREY, H, INK, M, PAPER, W, font, width as measure

SIZES = (34, 38, 43, 49, 56)          # text size in dots: about 8 to 13 point
TOP, BOTTOM = 96, H - 110
HEADS = {"h1": 1.75, "h2": 1.45, "h3": 1.2, "h4": 1.05, "h5": 1.0, "h6": 1.0}
BLOCKS = {"p", "div", "li", "blockquote", "pre", "section", "article", "figure", "figcaption", "tr", "dt", "dd", "header",
          "footer", "aside", "table", "ul", "ol", *HEADS}
MAX_ENTRY = 64 * 1024 * 1024          # refuse absurdly large entries


def local(tag):
    return tag.rsplit("}", 1)[-1]


class Chapter(HTMLParser):
    """turns a chapter into blocks: ('text', kind, [(style, word, glue)]) and ('image', name)"""

    def __init__(self, base):
        super().__init__(convert_charrefs=True)
        self.base, self.blocks, self.words, self.kind = base, [], [], "p"
        self.bold = self.italic = self.skip = self.pre = self.quote = 0
        self.glue, self.ids, self.lists = False, {}, []

    def flush(self):
        if self.words:
            self.blocks.append(("text", self.kind, self.words))
        self.words, self.glue = [], False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style", "head", "title"):
            self.skip += 1
        if tag in BLOCKS:
            self.flush()
            self.kind = tag if tag in HEADS or tag in ("li", "pre", "figcaption") else "quote" if self.quote else "p"
        if a.get("id"):
            self.ids.setdefault(a["id"], len(self.blocks))
        if tag == "blockquote":
            self.quote += 1
            self.kind = "quote"
        elif tag in ("ul", "ol"):
            self.lists.append(0 if tag == "ol" else None)
        elif tag == "li":
            mark = "–"
            if self.lists and self.lists[-1] is not None:
                self.lists[-1] += 1
                mark = f"{self.lists[-1]}."
            self.words.append(("text", mark, False))
        elif tag in ("b", "strong"):
            self.bold += 1
        elif tag in ("i", "em", "cite"):
            self.italic += 1
        elif tag == "pre":
            self.pre += 1
        elif tag == "br":
            self.words.append(("text", "\n", False))
            self.glue = False
        elif tag == "hr":
            self.flush()
            self.blocks.append(("rule",))
        elif tag in ("img", "image"):
            src = a.get("src") or a.get("xlink:href") or a.get("href")
            if src and not src.startswith(("data:", "http:", "https:")):
                self.flush()
                self.blocks.append(("image", posixpath.normpath(posixpath.join(self.base, unquote(src.split("#")[0])))))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in ("br", "hr", "img", "image"):
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head", "title"):
            self.skip = max(0, self.skip - 1)
        elif tag in ("b", "strong"):
            self.bold = max(0, self.bold - 1)
        elif tag in ("i", "em", "cite"):
            self.italic = max(0, self.italic - 1)
        if tag in BLOCKS:
            self.flush()
            if tag == "blockquote":
                self.quote = max(0, self.quote - 1)
            elif tag in ("ul", "ol") and self.lists:
                self.lists.pop()
            elif tag == "pre":
                self.pre = max(0, self.pre - 1)
            self.kind = "quote" if self.quote else "p"

    def handle_data(self, data):
        if self.skip:
            return
        style = "mono" if self.pre else "bold" if self.bold else "italic" if self.italic else "text"
        if self.pre:
            for i, line in enumerate(data.expandtabs(4).split("\n")):
                if i:
                    self.words.append((style, "\n", False))
                if line:
                    self.words.append((style, line.replace(" ", "\u00a0"), False))
            return
        parts = re.split(r"[ \t\r\n]+", data)
        for i, word in enumerate(parts):
            if i:
                self.glue = False
            if word:
                self.words.append((style, word, self.glue and bool(self.words) and self.words[-1][1] != "\n"))
                self.glue = True


class Epub:
    kind = "epub"

    def __init__(self, path):
        self.zip = zipfile.ZipFile(path)
        if "META-INF/encryption.xml" in self.zip.namelist() and b"EncryptedData" in self.read("META-INF/encryption.xml") \
                and "META-INF/rights.xml" in self.zip.namelist():
            raise ValueError("this book is locked by its shop")
        root = ET.fromstring(self.read("META-INF/container.xml"))
        opf = next(e.get("full-path") for e in root.iter() if local(e.tag) == "rootfile")
        self.base = posixpath.dirname(opf)
        self.opf = ET.fromstring(self.read(opf))
        self.items = {e.get("id"): e for e in self.opf.iter() if local(e.tag) == "item"}
        spine = [self.items.get(e.get("idref")) for e in self.opf.iter() if local(e.tag) == "itemref"]
        names = set(self.zip.namelist())
        self.spine = [n for n in (self.name(e.get("href")) for e in spine if e is not None) if n in names]
        if not self.spine:
            raise ValueError("this EPUB has no chapters")
        self.weights = [max(1, self.zip.getinfo(n).file_size) for n in self.spine]
        self.size, self.contrast, self.view = 2, 1, "page"
        self.parsed, self.laid = {}, {}

    def close(self):
        self.zip.close()

    def read(self, name):
        if self.zip.getinfo(name).file_size > MAX_ENTRY:
            raise ValueError("a file inside this book is too large")
        return self.zip.read(name)

    def name(self, href):
        return posixpath.normpath(posixpath.join(self.base, unquote(href.split("#")[0])))

    def chapter(self, n):
        if n not in self.parsed:
            raw = self.read(self.spine[n])
            m = re.search(rb'encoding=["\']([\w-]+)', raw[:200])
            try:
                text = raw.decode(m[1].decode() if m else "utf-8-sig", "replace")
            except LookupError:
                text = raw.decode("utf-8", "replace")
            c = Chapter(posixpath.dirname(self.spine[n]))
            c.feed(text)
            c.close()
            c.flush()
            self.parsed[n] = (c.blocks, c.ids)
            while len(self.parsed) > 4:
                self.parsed.pop(next(iter(self.parsed)))
        return self.parsed[n]

    def picture(self, name):
        try:
            im = Image.open(io.BytesIO(self.read(name)))
            if im.width * im.height > 60_000_000:
                return None
            if im.mode in ("RGBA", "LA", "P"):
                im = im.convert("RGBA")
                flat = Image.new("RGBA", im.size, "white")
                flat.alpha_composite(im)
                im = flat
            return im.convert("L")
        except (KeyError, OSError, ValueError, Image.DecompressionBombError):
            return None

    # ---- setting the text ----
    def lines(self, kind, words, x0, x1, start=0):
        """yields (start word, [(x, style, word)]) for one block"""
        px = SIZES[self.size]
        scale = HEADS.get(kind, .84 if kind in ("figcaption", "pre") else 1)
        f = {s: font("display" if kind in ("h1", "h2", "h3") else s, round(px * scale)) for s in ("text", "bold", "italic", "mono")}
        space = measure(f["text"], " ")
        justify = kind in ("p", "quote") and x1 - x0 > 20 * px
        row, width, first = [], 0, start

        def out(last):
            slack = (x1 - x0) - width
            gaps = sum(1 for r in row[1:] if not r[2])
            add = slack / gaps if justify and not last and gaps and slack / gaps < px * .9 else 0
            x, done = x0, []
            for i, (s, w, g, lw) in enumerate(row):
                if i and not g:
                    x += space + add
                done.append((x, f[s], w))
                x += lw
            return done
        i = start
        while i < len(words):
            s, w, g = words[i]
            if w == "\n":
                yield first, out(True)
                row, width, first = [], 0, i + 1
                i += 1
                continue
            lw = measure(f[s], w)
            need = lw + (0 if g or not row else space)
            if row and width + need > x1 - x0:
                back = len(row)
                while g and back > 1 and row[back - 1][2]:        # keep glued pieces on one line
                    back -= 1
                back = back - 1 if g and back > 1 else len(row)
                keep, row = row[back:], row[:back]
                width = sum(r[3] for r in row) + space * sum(1 for r in row[1:] if not r[2])
                yield first, out(False)
                first = i - len(keep)
                row, width = keep, sum(r[3] for r in keep) + space * sum(1 for r in keep[1:] if not r[2])
                if row:
                    row[0] = (row[0][0], row[0][1], False, row[0][3])
                need = lw + (0 if g or not row else space)
            while lw > x1 - x0 and len(w) > 1 and not row:          # a word longer than the line
                n = 1
                while n < len(w) and measure(f[s], w[:n + 1]) <= x1 - x0:
                    n += 1
                row, width = [(s, w[:n], False, measure(f[s], w[:n]))], x1 - x0
                yield first, out(True)
                row, width, w = [], 0, w[n:]
                lw = need = measure(f[s], w)
            row.append((s, w, g and bool(row), lw))
            width += need
            i += 1
        if row:
            yield first, out(True)

    def pages_of(self, n):
        """a chapter as pages: [(first [block, word], [drawing steps])]"""
        key = (n, self.size)
        if key in self.laid:
            return self.laid[key]
        px, pages, now, y = SIZES[self.size], [], [], TOP
        lead = round(px * 1.42)
        begin = [0, 0]
        blocks = self.chapter(n)[0]

        def turn(at):
            nonlocal now, y, begin
            if now:
                pages.append((begin, now))
            now, y, begin = [], TOP, at
        for b, block in enumerate(blocks):
            if block[0] == "rule":
                y += lead
                now.append(("rule", y))
                y += lead
            elif block[0] == "image":
                im = self.picture(block[1])
                if im is None:
                    continue
                room = BOTTOM - TOP
                k = min((W - 2 * M) / im.width, room / im.height, 2.2)
                w, h = max(1, round(im.width * k)), max(1, round(im.height * k))
                if y + h > BOTTOM:
                    turn([b, 0])
                now.append(("image", block[1], round((W - w) / 2), y, w, h))
                y += h + lead // 2
            else:
                _, kind, words = block
                step = round(px * HEADS[kind] * 1.28) if kind in HEADS else round(lead * .86) if kind in ("pre", "figcaption") else lead
                if kind in HEADS and now:
                    y += lead
                x0 = M + (px * 2 if kind in ("quote", "li") else 0)
                if kind in HEADS and y + step * 2 + lead * 2 > BOTTOM:
                    turn([b, 0])
                for first, row in self.lines(kind, words, x0, W - M):
                    if y + step > BOTTOM:
                        turn([b, first])
                    now.append(("row", y + round(step * .76), row, GREY if kind == "figcaption" else INK))
                    y += step
                y += lead // 2
        turn([len(blocks), 0])
        self.laid[key] = pages or [([0, 0], [])]
        while len(self.laid) > 4:
            self.laid.pop(next(iter(self.laid)))
        return self.laid[key]

    # place in the book: [chapter, block, word], so it survives a change of text size
    def start(self):
        return [0, 0, 0]

    def clean(self, at):
        try:
            c, b, w = (max(0, int(v)) for v in at)
            return [min(c, len(self.spine) - 1), b, w]
        except (TypeError, ValueError):
            return self.start()

    def find(self, at):
        pages, k = self.pages_of(at[0]), 0
        for i, (first, _) in enumerate(pages):
            if first <= list(at[1:]):
                k = i
        return pages, k

    def step(self, at, n):
        c = at[0]
        pages, k = self.find(at)
        k += n
        while k < 0:
            c -= 1
            if c < 0:
                return None
            pages = self.pages_of(c)
            k += len(pages)
        while k >= len(pages):
            k -= len(pages)
            c += 1
            if c >= len(self.spine):
                return None
            pages = self.pages_of(c)
        return [c, *pages[k][0]]

    def image(self, at):
        pages, k = self.find(at)
        im = Image.new("L", (W, H), PAPER)
        d = ImageDraw.Draw(im)
        for s in pages[k][1]:
            if s[0] == "row":
                for x, f, w in s[2]:
                    d.text((x, s[1]), w, font=f, fill=s[3], anchor="ls")
            elif s[0] == "rule":
                d.rectangle((W // 2 - 60, s[1], W // 2 + 60, s[1] + 1), fill=INK)
            else:
                p = self.picture(s[1])
                if p:
                    im.paste(p.resize((s[4], s[5]), Image.LANCZOS), (s[2], s[3]))
        return im

    def progress(self, at):
        pages, k = self.find(at)
        done = sum(self.weights[: at[0]]) + self.weights[at[0]] * (k + 1) / len(pages)
        return done / sum(self.weights)

    def where(self, at):
        pages, k = self.find(at)
        return f"{round(self.progress(at) * 100)} %  ·  {k + 1} of {len(pages)} in chapter"

    def jump(self, fraction):
        goal, total = fraction * sum(self.weights), 0
        for c, w in enumerate(self.weights):
            if total + w >= goal or c == len(self.weights) - 1:
                pages = self.pages_of(c)
                k = min(len(pages) - 1, max(0, int((goal - total) / w * len(pages))))
                return [c, *pages[k][0]]
            total += w

    def contents(self):
        out, index = [], {n: i for i, n in enumerate(self.spine)}

        def add(level, title, href, base):
            name, _, frag = href.partition("#")
            c = index.get(posixpath.normpath(posixpath.join(base, unquote(name))))
            if c is None:
                return
            block = self.chapter(c)[1].get(unquote(frag), 0) if frag else 0
            out.append((level, " ".join(title.split()) or "Untitled", [c, block, 0], str(len(out) + 1)))
        nav = next((e for e in self.items.values() if "nav" in (e.get("properties") or "").split()), None)
        ncx = next((e for e in self.items.values() if e.get("media-type") == "application/x-dtbncx+xml"), None)
        try:
            if nav is not None:
                n = self.name(nav.get("href"))
                tree = ET.fromstring(re.sub(rb"&(?!amp;|lt;|gt;|quot;|apos;|#)\w+;", b" ", self.read(n)))

                def walk(e, level):
                    for li in (x for x in e if local(x.tag) == "li"):
                        a = next((x for x in li if local(x.tag) == "a"), None)
                        if a is not None:
                            add(level, "".join(a.itertext()), a.get("href") or "", posixpath.dirname(n))
                        for ol in (x for x in li if local(x.tag) == "ol"):
                            walk(ol, level + 1)
                for el in tree.iter():
                    if local(el.tag) == "nav" and any(k.endswith("type") and v == "toc" for k, v in el.attrib.items()):
                        for ol in (x for x in el if local(x.tag) == "ol"):
                            walk(ol, 0)
            if not out and ncx is not None:
                n = self.name(ncx.get("href"))

                def points(e, level):
                    for p in (x for x in e if local(x.tag) == "navPoint"):
                        text = next(("".join(x.itertext()) for x in p if local(x.tag) == "navLabel"), "")
                        src = next((x.get("src") for x in p if local(x.tag) == "content"), "")
                        add(level, text, src or "", posixpath.dirname(n))
                        points(p, level + 1)
                for el in ET.fromstring(self.read(n)).iter():
                    if local(el.tag) == "navMap":
                        points(el, 0)
        except (ET.ParseError, KeyError, ValueError):
            pass
        return out

    def cover(self):
        for e in self.items.values():
            if "cover-image" in (e.get("properties") or ""):
                return self.picture(self.name(e.get("href")))
        for e in self.opf.iter():
            if local(e.tag) == "meta" and e.get("name") == "cover" and e.get("content") in self.items:
                return self.picture(self.name(self.items[e.get("content")].get("href")))
        return None
