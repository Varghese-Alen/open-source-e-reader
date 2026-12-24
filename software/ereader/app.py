"""The reader itself: screens, keys and the scroll dial. Knows nothing about hardware."""
import threading
import time

from PIL import Image, ImageOps

from . import library
from .epub import SIZES, Epub
from .pdf import CURVES, FOOT, Pdf
from .type import GREY, H, INK, M, PAPER, RULE, SOFT, W, canvas, col, fit, font, label, rule, wrap

KEYS = ("power", "back", "select", "prev", "next", "up", "down")     # up and down are one click of the dial
VIEWS = {"page": "Whole page", "wide": "Full width", "zoom": "Large"}
CLEAR = ("As printed", "Clearer", "Strong")
ROWS, ROW_H, LIST_Y = 7, 118, 922


def open_book(path):
    return {"pdf": Pdf, "epub": Epub}[path.suffix.lower().lstrip(".")](path)


class App:
    def __init__(self, folders, state, address=lambda: None, battery=lambda: None, receiver=None):
        self.folders, self.state, self.address, self.battery, self.receiver = folders, state, address, battery, receiver
        self.lock, self.asleep, self.note = threading.RLock(), False, None
        self.doc = self.book = self.at = None
        self.screen, self.pick, self.toc, self.goal = "library", 0, [], 0.0
        self.home = True                       # the menu was opened from the library, not from a book
        self.tone = "page"                     # how the screen should refresh: page, fast or clean
        self.covers = {}
        self.refresh()
        last = next((b for b in self.books if b.id == state.data.get("last")), None)
        if last:
            self.open(last)

    # ---- books ----
    def refresh(self):
        self.books = library.scan(self.folders)
        by = {b.id: b for b in self.books}
        self.now = next((by[i] for i in self.state.recent() if i in by), None)

    def open(self, book):
        self.shut()
        try:
            doc = open_book(book.path)
            s = self.state.settings
            doc.view, doc.contrast = s["view"] if s["view"] in VIEWS else "page", s["contrast"] % len(CURVES)
            if doc.kind == "epub":
                doc.size = min(max(0, s["text"]), len(SIZES) - 1)
            place = self.state.place(book.id)
            at = doc.clean(place["at"] or doc.start())
            doc.where(at)                       # touches the page, so a damaged file fails here and not later
        except Exception as e:                  # a bad file must never stop the reader
            self.note = f"Cannot open this book: {str(e)[:80] or type(e).__name__}"
            self.screen = "library"
            return False
        self.doc, self.book, self.at, self.screen, self.note = doc, book, at, "read", None
        place["opened"] = time.time()
        self.state.data["last"], self.now = book.id, book
        self.remember()
        return True

    def shut(self):
        if self.doc:
            self.remember()
            self.doc.close()
        self.doc = self.book = None

    def remember(self):
        if self.doc:
            p = self.state.place(self.book.id)
            p["at"], p["done"] = list(self.at), round(self.doc.progress(self.at), 4)
        self.state.save()

    def cover_of(self, book):
        """cover picture from Calibre, else from the file, else None"""
        if book.id not in self.covers:
            im = None
            try:
                if book.cover:
                    im = Image.open(book.cover).convert("L")
                elif self.doc and self.book.id == book.id:
                    im = self.doc.cover()
                else:
                    d = open_book(book.path)
                    im = d.cover()
                    d.close()
            except Exception:
                im = None
            if len(self.covers) > 6:
                self.covers.clear()
            self.covers[book.id] = im
        return self.covers[book.id]

    # ---- keys ----
    def key(self, k):
        """handles one key press; returns True when the screen must be drawn again"""
        with self.lock:
            if k == "power":
                self.asleep = not self.asleep
                if self.asleep:
                    self.stop_receiver()
                    self.remember()
                self.tone = "clean"
                return True
            if self.asleep:
                self.asleep, self.tone = False, "clean"
                return True
            self.tone = "page"
            before = (self.screen, self.pick, self.at, self.note, self.goal)
            had, self.note = self.note, None
            result = getattr(self, "on_" + self.screen)({"up": "up", "down": "down"}.get(k, k))
            return bool(result) or had is not None or before != (self.screen, self.pick, self.at, self.note, self.goal)

    def sleep(self):
        with self.lock:
            if not self.asleep:
                self.key("power")

    def roll(self, k, n, page):
        """moves the selection in a list of n lines"""
        move = {"up": -1, "down": 1, "prev": -page, "next": page}.get(k)
        if move is None or not n:
            return False
        self.pick = min(n - 1, max(0, self.pick + move))
        self.tone = "fast"
        return True

    def entries(self):
        return ([self.now] if self.now else []) + self.books

    def on_library(self, k):
        items = self.entries()
        if k == "select" and items:
            return self.open(items[self.pick]) or True
        if k == "back":
            self.screen, self.pick, self.home = "menu", 0, True
            return True
        head = 1 if self.now else 0
        if k in ("prev", "next") and items:      # a whole page of the list
            i = max(0, self.pick - head)
            i = (i // ROWS + (1 if k == "next" else -1)) * ROWS
            self.pick = 0 if i < 0 else min(len(items) - 1, (i if i < len(self.books) else self.pick - head) + head)
            return True
        old = (self.pick - head) // ROWS
        moved = self.roll(k, len(items), ROWS)
        if (self.pick - head) // ROWS != old and self.pick >= head and old >= 0:
            self.tone = "page"
        return moved

    def on_read(self, k):
        if k in ("next", "down", "prev", "up"):
            at = self.doc.step(self.at, 1 if k in ("next", "down") else -1)
            if at is None:
                self.note = "End of the book" if k in ("next", "down") else "Start of the book"
            else:
                self.at = at
                self.remember()
            return True
        if k == "select":
            self.screen, self.pick, self.home = "menu", 0, False
        if k == "back":
            self.remember()
            self.screen, self.pick = "library", 0
        return True

    def menu(self):
        s = self.state.settings
        out = []
        if self.home:
            if self.doc:
                out.append(("resume", "Back to the book", self.doc.where(self.at)))
        else:
            marks = self.state.place(self.book.id)["marks"]
            here = list(self.at) in marks
            out += [("contents", "Contents", ""), ("goto", "Go to", f"{round(self.doc.progress(self.at) * 100)} %"),
                    ("mark", "Remove bookmark" if here else "Bookmark this page", ""), ("marks", "Bookmarks", str(len(marks) or ""))]
            if self.doc.kind == "pdf":
                out += [("view", "View", VIEWS[self.doc.view]), ("contrast", "Contrast", CLEAR[self.doc.contrast])]
            else:
                out += [("text", "Text size", f"{s['text'] + 1} of {len(SIZES)}")]
        if self.receiver:
            out += [("send", "Send books", "")]
        return out + [("library", "Library", str(len(self.books)))]

    def on_menu(self, k):
        items = self.menu()
        if k == "back":
            self.screen, self.pick = ("library" if self.home else "read"), 0
            return True
        if k != "select":
            return self.roll(k, len(items), len(items))
        name, s = items[self.pick][0], self.state.settings
        if name == "resume":
            self.screen = "read"
        elif name == "library":
            self.refresh()
            self.screen, self.pick = "library", 0
        elif name == "contents":
            self.toc = self.doc.contents()
            self.open_list("This book has no contents list")
        elif name == "marks":
            self.toc = [(0, self.doc.where(a), a, "") for a in sorted(self.state.place(self.book.id)["marks"])]
            self.open_list("No bookmarks yet")
        elif name == "goto":
            self.screen, self.goal = "goto", self.doc.progress(self.at)
        elif name == "mark":
            marks, here = self.state.place(self.book.id)["marks"], list(self.at)
            marks.remove(here) if here in marks else marks.append(here)
            self.state.save()
        elif name == "view":
            names = list(VIEWS)
            self.doc.view = s["view"] = names[(names.index(self.doc.view) + 1) % len(names)]
            self.at = [self.at[0], 0]
            self.state.save()
        elif name == "contrast":
            self.doc.contrast = s["contrast"] = (self.doc.contrast + 1) % len(CLEAR)
            self.state.save()
        elif name == "text":
            self.doc.size = s["text"] = (s["text"] + 1) % len(SIZES)
            self.state.save()
        elif name == "send":
            if self.receiver.start(self.arrived):
                self.screen = "send"
            else:
                self.note = "Wi-Fi is not connected"
        return True

    def open_list(self, empty):
        if not self.toc:
            self.note = empty
            return
        self.screen, self.pick = "contents", 0
        for i, line in enumerate(self.toc):      # start at the current chapter
            if list(line[2]) <= list(self.at):
                self.pick = i

    def on_contents(self, k):
        if k == "back":
            self.screen, self.pick = "menu", 0
        elif k == "select":
            self.at, self.screen = self.doc.clean(self.toc[self.pick][2]), "read"
            self.remember()
        else:
            old = self.pick // 14
            self.roll(k, len(self.toc), 14)
            if self.pick // 14 != old:
                self.tone = "page"
        return True

    def on_goto(self, k):
        step = {"up": -.01, "down": .01, "prev": -.1, "next": .1}.get(k)
        if step:
            self.goal, self.tone = min(1.0, max(0.0, self.goal + step)), "fast"
        elif k == "select":
            self.at, self.screen = self.doc.clean(self.doc.jump(self.goal)), "read"
            self.remember()
        else:
            self.screen, self.pick = "menu", 0
        return True

    def on_send(self, k):
        if k in ("back", "select"):
            self.stop_receiver()
            self.refresh()
            self.screen, self.pick = "library", 0
            return True
        return False

    def stop_receiver(self):
        if self.receiver:
            self.receiver.stop()
        if self.screen == "send":
            self.screen, self.pick = "library", 0
            self.refresh()

    def arrived(self, title):
        with self.lock:
            self.note = f"Received: {title}"
            self.tone = "fast"
            self.refresh()

    # ---- drawing ----
    def draw(self):
        with self.lock:
            if self.asleep:
                return self.draw_sleep()
            im = getattr(self, "draw_" + self.screen)()
            if self.note:
                self.draw_note(im)
            return im

    def ready_next(self):
        """draws the next page ahead of time, so a page turn feels quick"""
        with self.lock:
            if self.screen == "read" and self.doc and not self.asleep:
                at = self.doc.step(self.at, 1)
                if at:
                    self.doc.image(at)

    def head(self, d, left, right=None):
        label(d, (M, 112), left, fill=INK)
        b = self.battery()
        label(d, (W - M, 112), right or (f"{b} %" if b is not None else ""), anchor="rs", fill=INK)

    def draw_note(self, im):
        from PIL import ImageDraw
        d, f = ImageDraw.Draw(im), font("text", 36)
        lines = wrap(self.note, f, W - 2 * M - 80, 2)
        y = H - 100 - 52 * len(lines) - 60
        d.rectangle((M, y, W - M, y + 52 * len(lines) + 56), fill=INK)
        for i, t in enumerate(lines):
            d.text((M + 40, y + 62 + i * 52), t, font=f, fill=PAPER, anchor="ls")

    def draw_library(self):
        im, d = canvas()
        self.head(d, "E-Reader")
        d.text((M - 6, 268), "Library", font=font("display", 124), fill=INK, anchor="ls")
        n = len(self.books)
        d.text((W - M, 268), f"{n} book" + ("" if n == 1 else "s"), font=font("accent", 50), fill=GREY, anchor="rs")
        rule(d, 312)
        if not n:
            f = font("text", 42)
            for i, t in enumerate(wrap("No books yet. Open the menu with the back key and choose Send books, or copy PDF and EPUB files into the Books folder.", f, 9 * (col(1) - col(0)))):
                d.text((M, 420 + i * 62), t, font=f, fill=INK, anchor="ls")
            return im
        head = 1 if self.now else 0
        if self.now:
            self.draw_now(im, d, self.pick == 0)
        y0 = LIST_Y if self.now else 330
        rows = ROWS if self.now else ROWS
        sel = self.pick - head
        first = max(0, sel) // rows * rows
        for i, b in enumerate(self.books[first:first + rows]):
            self.draw_row(d, y0 + i * ROW_H, first + i, b, first + i == sel)
        pages = (n - 1) // rows + 1
        label(d, (M, H - 62), "Turn: choose   Select: open   Back: menu", 24, SOFT)
        label(d, (W - M, H - 62), f"{first // rows + 1} / {pages}", 28, INK, "rs")
        return im

    def draw_now(self, im, d, on):
        b, x, y, bw, bh = self.now, M, 352, 372, 496
        c = self.cover_of(b) or self.plain_cover(b)
        c = ImageOps.fit(c, (bw, bh), Image.LANCZOS)
        im.paste(c, (x, y))
        d.rectangle((x, y, x + bw - 1, y + bh - 1), outline=INK, width=2)
        x = col(4)
        width = W - M - x
        label(d, (x, y + 26), "Continue reading", 26, GREY)
        f = font("display", 60)
        ty = y + 104
        for t in wrap(b.title, f, width, 4):
            d.text((x, ty), t, font=f, fill=INK, anchor="ls")
            ty += 74
        if b.author:
            d.text((x, ty + 6), fit(b.author, font("accent", 42), width), font=font("accent", 42), fill=GREY, anchor="ls")
        done = self.state.place(b.id)["done"]
        by = y + bh - 2
        d.rectangle((x, by - 5, x + width, by - 4), fill=RULE)
        d.rectangle((x, by - 9, x + round(width * done), by), fill=INK)
        label(d, (W - M, by - 34), f"{round(done * 100)} %", 28, INK, "rs")
        if on:
            d.rectangle((x, by - 82, x + 190, by - 26), fill=INK)
            label(d, (x + 95, by - 44), "Open", 28, PAPER, "ms")
        rule(d, LIST_Y - 34)

    def draw_row(self, d, y, i, b, on):
        fg, soft = (PAPER, PAPER) if on else (INK, GREY)
        if on:
            d.rectangle((M - 24, y, W - M + 24, y + ROW_H - 1), fill=INK)
        else:
            rule(d, y + ROW_H - 1, fill=RULE, w=1)
        label(d, (M, y + 54), f"{i + 1:02d}", 28, soft)
        x, right = col(1), col(11) - 30
        f = font("display", 42)
        d.text((x, y + 56), fit(b.title, f, right - x), font=f, fill=fg, anchor="ls")
        f = font("text", 28)
        d.text((x, y + 97), fit(b.author or b.path.parent.name, f, right - x), font=f, fill=soft, anchor="ls")
        done = self.state.data["places"].get(b.id, {}).get("done", 0)
        label(d, (W - M, y + 54), f"{round(done * 100)} %" if done else b.format, 28, soft, "rs")

    def draw_read(self):
        im = self.doc.image(self.at)
        from PIL import ImageDraw
        d = ImageDraw.Draw(im)
        y = H - FOOT
        d.rectangle((0, y, W, H), fill=PAPER)
        rule(d, y + 6, fill=RULE, w=1)
        d.rectangle((M, y + 4, M + round((W - 2 * M) * self.doc.progress(self.at)), y + 7), fill=INK)
        label(d, (M, H - 13), self.doc.where(self.at), 24, INK)
        b = self.battery()
        marked = list(self.at) in self.state.place(self.book.id)["marks"]
        label(d, (W - M, H - 13), ("Bookmark   " if marked else "") + (f"{b} %" if b is not None else ""), 24, INK, "rs")
        return im

    def draw_lines(self, d, items, y, step, size, draw):
        for i, it in enumerate(items):
            on = i == self.pick
            if on:
                d.rectangle((M - 24, y, W - M + 24, y + step - 1), fill=INK)
            else:
                rule(d, y + step - 1, fill=RULE, w=1)
            draw(d, y + round(step * .64), it, PAPER if on else INK, PAPER if on else GREY)
            y += step

    def draw_menu(self):
        im, d = canvas()
        self.head(d, "Menu")
        title = self.book.title if not self.home else "E-Reader"
        f = font("display", 76)
        y = 244
        for t in wrap(title, f, col(10) - M, 3):
            d.text((M - 3, y), t, font=f, fill=INK, anchor="ls")
            y += 92
        if not self.home and self.book.author:
            d.text((M, y - 14), fit(self.book.author, font("accent", 46), col(10) - M), font=font("accent", 46), fill=GREY, anchor="ls")
            y += 40
        rule(d, y + 4)

        def line(d, base, it, fg, soft):
            d.text((M, base), it[1], font=font("text", 48), fill=fg, anchor="ls")
            label(d, (W - M, base), it[2], 30, soft, "rs")
        self.draw_lines(d, self.menu(), y + 6, 124, 48, line)
        label(d, (M, H - 62), "Turn: choose   Select: change   Back: close", 24, SOFT)
        return im

    def draw_contents(self):
        im, d = canvas()
        self.head(d, fit(self.book.title, font("mono", 22), 900), f"{self.pick + 1} / {len(self.toc)}")
        d.text((M - 4, 250), "Contents" if self.toc[0][3] else "Bookmarks", font=font("display", 96), fill=INK, anchor="ls")
        rule(d, 296)
        first = self.pick // 14 * 14
        y = 298
        for i, (level, title, _, page) in enumerate(self.toc[first:first + 14], first):
            on, step = i == self.pick, 102
            if on:
                d.rectangle((M - 24, y, W - M + 24, y + step - 1), fill=INK)
            else:
                rule(d, y + step - 1, fill=RULE, w=1)
            x, f = M + min(level, 3) * 56, font("text" if level else "display", 38 if level else 42)
            d.text((x, y + 65), fit(title, f, W - M - 150 - x), font=f, fill=PAPER if on else INK, anchor="ls")
            label(d, (W - M, y + 65), page, 30, PAPER if on else GREY, "rs")
            y += step
        return im

    def draw_goto(self):
        im, d = canvas()
        self.head(d, "Go to")
        at = self.doc.clean(self.doc.jump(self.goal))
        d.text((M - 14, 640), f"{round(self.goal * 100)}", font=font("display", 420), fill=INK, anchor="ls")
        d.text((W - M, 640), "percent", font=font("accent", 64), fill=GREY, anchor="rs")
        rule(d, 740, fill=RULE, w=2)
        d.rectangle((M, 732, M + round((W - 2 * M) * self.goal), 749), fill=INK)
        label(d, (M, 830), self.doc.where(at), 34, INK)
        here = None
        for line in self.doc.contents() if self.doc.kind == "pdf" else []:
            if list(line[2]) <= list(at):
                here = line[1]
        if here:
            f = font("display", 56)
            for i, t in enumerate(wrap(here, f, col(9) - M, 3)):
                d.text((M, 960 + i * 72), t, font=f, fill=INK, anchor="ls")
        label(d, (M, H - 62), "Turn: 1 %   Prev, next: 10 %   Select: go", 24, SOFT)
        return im

    def draw_send(self):
        im, d = canvas()
        self.head(d, "Send books")
        d.text((M - 4, 268), "Send books", font=font("display", 124), fill=INK, anchor="ls")
        rule(d, 312)
        label(d, (M, 420), "1  Address", 28, GREY)
        d.text((M, 500), self.receiver.address or "", font=font("mono", 58), fill=INK, anchor="ls")
        label(d, (M, 640), "2  Code", 28, GREY)
        d.text((M - 6, 820), f"{self.receiver.code[:3]} {self.receiver.code[3:]}", font=font("mono", 170), fill=INK, anchor="ls")
        rule(d, 900, fill=RULE)
        f = font("text", 42)
        text = "Open the address in a browser on the same Wi-Fi, or use the E-Reader button in Calibre. Receiving stops when you leave this page."
        for i, t in enumerate(wrap(text, f, col(10) - M)):
            d.text((M, 990 + i * 62), t, font=f, fill=INK, anchor="ls")
        label(d, (M, H - 62), "Back: finish", 24, SOFT)
        return im

    # ---- the cover shown while the reader is off ----
    def plain_cover(self, book):
        im, d = canvas()
        d.rectangle((0, 0, W, round(H * .62)), fill=INK)
        f = font("display", 132)
        for i, t in enumerate(wrap(book.title, f, W - 2 * M, 6)):
            d.text((M - 6, 260 + i * 158), t, font=f, fill=PAPER, anchor="ls")
        d.text((M, H - 480), book.author or "", font=font("accent", 76), fill=INK, anchor="ls")
        label(d, (M, H - 96), book.format, 34, INK)
        return im

    def draw_sleep(self):
        book = self.book or self.now
        if not book:
            im, d = canvas()
            d.text((M - 14, 520), "Reader", font=font("display", 380), fill=INK, anchor="ls")
            rule(d, 600)
            label(d, (M, 670), "Press the plum key to read", 32, INK)
            return im
        c = self.cover_of(book) or self.plain_cover(book)
        k = (c.width / c.height) / (W / H)
        if .86 < k < 1.16:                         # close to the screen shape: fill it, like a printed cover
            return ImageOps.fit(c, (W, H), Image.LANCZOS)
        im, d = canvas()
        c = ImageOps.contain(c, (W, H - 250), Image.LANCZOS)
        im.paste(c, ((W - c.width) // 2, (H - 250 - c.height) // 2))
        rule(d, H - 220)
        d.text((M, H - 130), fit(book.title, font("display", 58), W - 2 * M), font=font("display", 58), fill=INK, anchor="ls")
        d.text((M, H - 64), fit(book.author or "", font("accent", 42), W - 2 * M), font=font("accent", 42), fill=GREY, anchor="ls")
        return im
