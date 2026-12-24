"""PDF pages. White margins are cut off, so textbook pages use the whole screen."""
import threading
from collections import OrderedDict

import pypdfium2 as pdfium
from PIL import Image, ImageChops

from .type import H, W

FOOT = 52                         # height kept free for the page number line
AREA = (W, H - FOOT)
PAD = 18                          # white kept around the text, in screen dots
CURVES = {0: None, 1: (24, 224), 2: (64, 192)}      # contrast: as printed, clearer, strong
PDFIUM = threading.RLock()        # the PDF library must only be used by one thread at a time


def ink_box(im):
    """box around everything that is not background; tiny specks near the edge are ignored"""
    g = im.convert("L")
    bg = max(g.histogram()[i] and i for i in range(256))
    m = ImageChops.invert(g).point(lambda v: 255 if v > max(40, 255 - bg + 32) else 0)
    w, h = m.size
    rows = m.resize((1, h), Image.BOX).tobytes()
    cols = m.resize((w, 1), Image.BOX).tobytes()
    ys = [i for i, v in enumerate(rows) if v > 0]
    xs = [i for i, v in enumerate(cols) if v > 0]
    if not xs or not ys:
        return None
    return xs[0], ys[0], xs[-1] + 1, ys[-1] + 1


class Pdf:
    kind = "pdf"

    def __init__(self, path):
        with PDFIUM:
            self.doc = pdfium.PdfDocument(str(path))
            self.pages = len(self.doc)
        if not self.pages:
            raise ValueError("this PDF has no pages")
        self.boxes, self.cache, self.view, self.contrast = {}, OrderedDict(), "page", 1

    def close(self):
        with PDFIUM:
            self.cache.clear()
            self.doc.close()

    # place in the book: [page, part]
    def start(self):
        return [0, 0]

    def clean(self, at):
        try:
            p = min(max(0, int(at[0])), self.pages - 1)
            return [p, min(max(0, int(at[1])), self.parts(p) - 1)]
        except (TypeError, ValueError, IndexError):
            return self.start()

    def _box(self, page):
        """part of the page that holds ink, as fractions of the page"""
        if page not in self.boxes:
            with PDFIUM:
                pg = self.doc[page]
                w, h = pg.get_size()
                im = pg.render(scale=400 / max(w, h), grayscale=True).to_pil()
                pg.close()
            b = ink_box(im) or (0, 0, *im.size)
            x0, y0, x1, y1 = b[0] / im.width, b[1] / im.height, b[2] / im.width, b[3] / im.height
            if (x1 - x0) < .25 or (y1 - y0) < .15:        # nearly empty page: do not blow it up
                x0, y0, x1, y1 = 0, 0, 1, 1
            self.boxes[page] = (max(0, x0 - .004), max(0, y0 - .004), min(1, x1 + .004), min(1, y1 + .004), w, h)
        return self.boxes[page]

    def _scale(self, page):
        x0, y0, x1, y1, w, h = self._box(page)
        bw, bh = (x1 - x0) * w, (y1 - y0) * h
        aw, ah = AREA[0] - 2 * PAD, AREA[1] - 2 * PAD
        s = min(aw / bw, ah / bh)
        if self.view == "wide":
            s = min(aw / bw, 3 * ah / bh)
        elif self.view == "zoom":
            s = min(1.5 * aw / bw, 4 * ah / bh)
        return s, bw * s, bh * s

    def _tiles(self, page):
        """parts of a page in reading order; neighbours overlap a little so no line is lost"""
        s, bw, bh = self._scale(page)
        aw, ah = AREA[0] - 2 * PAD, AREA[1] - 2 * PAD

        def cuts(size, room, lap):
            if size <= room + 1:
                return [0]
            n = 1
            while room + (n - 1) * (room - lap) < size - 1:
                n += 1
            return [round(i * (size - room) / (n - 1)) for i in range(n)]
        return s, bw, bh, [(x, y) for x in cuts(bw, aw, 60) for y in cuts(bh, ah, 90)]

    def parts(self, page):
        return len(self._tiles(page)[3])

    def step(self, at, n):
        """n parts forward or back; None at either end of the book"""
        p, k = at
        k += n
        while k < 0:
            p -= 1
            if p < 0:
                return None
            k += self.parts(p)
        while k >= self.parts(p):
            k -= self.parts(p)
            p += 1
            if p >= self.pages:
                return None
        return [p, k]

    def image(self, at):
        key = (*at, self.view, self.contrast)
        with PDFIUM:
            if key in self.cache:
                self.cache.move_to_end(key)
                return self.cache[key].copy()
            page, k = at
            s, bw, bh, tiles = self._tiles(page)
            x0, y0, x1, y1, w, h = self._box(page)
            tx, ty = tiles[min(k, len(tiles) - 1)]
            aw, ah = AREA[0] - 2 * PAD, AREA[1] - 2 * PAD
            left, top = x0 * w * s + tx, y0 * h * s + ty
            cw, ch = min(aw, bw), min(ah, bh)
            crop = (left / s, max(0, h - (top + ch) / s), max(0, w - (left + cw) / s), top / s)
            pg = self.doc[page]
            im = pg.render(scale=s, grayscale=True, crop=crop).to_pil().convert("L")
            pg.close()
            c = CURVES[self.contrast]
            if c:
                lo, hi = c
                im = im.point([max(0, min(255, round((v - lo) * 255 / (hi - lo)))) for v in range(256)])
            out = Image.new("L", (W, H), 255)
            y = PAD if len(tiles) > 1 or im.height > ah * .9 else PAD + round((ah - im.height) / 3)
            out.paste(im, (round((W - im.width) / 2), y))
            self.cache[key] = out
            while len(self.cache) > 4:                 # about 2.6 MB each
                self.cache.popitem(last=False)
            return out.copy()

    def progress(self, at):
        return (at[0] + (at[1] + 1) / self.parts(at[0])) / self.pages

    def where(self, at):
        n = self.parts(at[0])
        return f"{at[0] + 1} / {self.pages}" + (f"  ·  part {at[1] + 1} of {n}" if n > 1 else "")

    def contents(self):
        out = []
        with PDFIUM:
            for b in self.doc.get_toc(max_depth=12):
                if b.level > 2:
                    continue
                dest = b.get_dest()
                n = dest.get_index() if dest else None
                if n is not None and 0 <= n < self.pages:
                    out.append((b.level, (b.get_title() or "").strip() or "Untitled", [n, 0], str(n + 1)))
        return out

    def cover(self):
        with PDFIUM:
            pg = self.doc[0]
            w, h = pg.get_size()
            im = pg.render(scale=min(W / w, H / h), grayscale=True).to_pil().convert("L")
            pg.close()
        return im

    def jump(self, fraction):
        return [min(self.pages - 1, max(0, round(fraction * (self.pages - 1)))), 0]
