import base64
import json
import random
import struct
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parents[1]), str(Path(__file__).parent)]
import make_books as make  # noqa: E402
from ereader import controls, library  # noqa: E402
from ereader.app import KEYS, App  # noqa: E402
from ereader.epub import Epub  # noqa: E402
from ereader.pdf import Pdf  # noqa: E402
from ereader.receiver import Receiver  # noqa: E402
from ereader.type import H, W  # noqa: E402


class Case(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.dir = Path(self.t.name)
        self.books = self.dir / "Books"
        self.books.mkdir()

    def app(self, **k):
        a = App([self.books], library.State(self.dir / "state.json"), **k)
        self.addCleanup(a.shut)
        return a


class Engines(Case):
    def walk(self, d):
        at, seen = d.start(), []
        while at:
            seen.append(at)
            at = d.step(at, 1)
        back, at = [], seen[-1]
        while at:
            back.append(at)
            at = d.step(at, -1)
        self.assertEqual(seen, back[::-1])
        self.assertAlmostEqual(d.progress(seen[-1]), 1)
        return seen

    def test_pdf(self):
        d = Pdf(make.pdf(self.books / "a.pdf"))
        self.addCleanup(d.close)
        for view in ("page", "wide", "zoom"):
            d.view = view
            for at in self.walk(d):
                self.assertEqual(d.image(at).size, (W, H))

    def test_pdf_margins_are_cut(self):
        d = Pdf(make.pdf(self.books / "a.pdf"))
        self.addCleanup(d.close)
        x0, y0, x1, y1, *_ = d._box(1)
        self.assertGreater(x0, .1)
        self.assertLess(x1, .92)

    def test_epub_all_sizes(self):
        d = Epub(make.epub(self.books / "a.epub"))
        self.addCleanup(d.close)
        counts = []
        for d.size in range(5):
            counts.append(len(self.walk(d)))
            for c in range(len(d.spine)):
                for _, steps in d.pages_of(c):
                    for s in steps:
                        if s[0] == "row":
                            for x, f, w in s[2]:
                                self.assertLessEqual(x + f.getlength(w), W - 84 + 1.5, (d.size, w))
        self.assertEqual(counts, sorted(counts))

    def test_epub_keeps_every_word(self):
        d = Epub(make.epub(self.books / "a.epub"))
        self.addCleanup(d.close)
        want = "".join(w for b in d.chapter(0)[0] if b[0] == "text" for _, w, _ in b[2] if w != "\n")
        got = "".join(w for _, steps in d.pages_of(0) for s in steps if s[0] == "row" for _, _, w in s[2])
        self.assertEqual(want, got)

    def test_epub_place_survives_text_size(self):
        d = Epub(make.epub(self.books / "a.epub"))
        self.addCleanup(d.close)
        at = d.step(d.start(), 4)
        d.size = 4
        pages, k = d.find(at)
        self.assertLessEqual(pages[k][0], at[1:])
        self.assertTrue(k + 1 == len(pages) or pages[k + 1][0] > at[1:])

    def test_contents(self):
        d = Epub(make.epub(self.books / "a.epub"))
        self.addCleanup(d.close)
        toc = d.contents()
        self.assertEqual(len(toc), 8)
        self.assertGreater(toc[1][2][1], 0)


class Library(Case):
    def test_calibre(self):
        make.calibre_library(self.dir / "cal")
        before = (self.dir / "cal" / "metadata.db").read_bytes()
        b, = library.scan([self.dir / "cal"])
        self.assertEqual((b.title, b.author, b.format), ("Notes on the Page", "A. Reader & Second, Name", "epub"))
        self.assertTrue(b.cover.is_file())
        self.assertEqual(before, (self.dir / "cal" / "metadata.db").read_bytes())

    def test_damaged_state_is_ignored(self):
        for text in ("", "{", "[]", '{"settings": 3}'):
            (self.dir / "state.json").write_text(text)
            self.assertEqual(library.State(self.dir / "state.json").settings["text"], 2)


class Screens(Case):
    def test_reading_place_comes_back(self):
        make.epub(self.books / "a.epub")
        a = self.app()
        for k in ("select", "next", "down", "down"):
            a.key(k)
        at = a.at
        a.shut()
        b = self.app()
        self.assertEqual((b.screen, b.at), ("read", at))

    def test_sleep_shows_cover_and_returns_to_page(self):
        make.epub(self.books / "a.epub")
        a = self.app()
        a.key("select")
        a.key("next")
        page = a.draw()
        a.key("power")
        self.assertEqual(a.draw().size, (W, H))
        self.assertNotEqual(a.draw().tobytes(), page.tobytes())
        a.key("next")                                   # any key wakes it and does not turn the page
        self.assertEqual(a.draw().tobytes(), page.tobytes())

    def test_damaged_book(self):
        (self.books / "bad.pdf").write_bytes(b"%PDF nothing")
        (self.books / "bad.epub").write_bytes(b"PK nothing")
        a = self.app()
        for _ in range(2):
            a.key("select")
            self.assertIn("Cannot open", a.note)
            a.draw()
            a.key("down")

    def test_random_keys(self):
        """thousands of random keys on every screen; nothing may fail"""
        make.epub(self.books / "a.epub", chapters=2)
        make.epub(self.books / "b.epub", "No Cover", with_cover=False, chapters=1)
        make.pdf(self.books / "c.pdf", 3)
        (self.books / "bad.pdf").write_bytes(b"%PDF nothing")
        r, a, seen = random.Random(7), self.app(receiver=Receiver(self.books, 0, "127.0.0.1")), set()
        for i in range(4000):
            a.key(r.choice(KEYS + ("select", "down", "down")))
            seen.add("sleep" if a.asleep else a.screen)
            if i % 40 == 0:
                self.assertEqual(a.draw().size, (W, H))
        a.stop_receiver()
        self.assertEqual(seen, {"sleep", "library", "read", "menu", "contents", "goto", "send"})


class Sending(Case):
    def send(self, r, body, code=None, cover=b"", **meta):
        h = {"X-Code": code or r.code, "X-Meta": base64.b64encode(json.dumps(meta).encode()).decode(), "X-Cover-Length": str(len(cover))}
        try:
            with urllib.request.urlopen(urllib.request.Request(r.address + "/book", cover + body, h), timeout=10) as f:
                return f.status
        except urllib.error.HTTPError as e:
            return e.code

    def test_receive(self):
        src, got = make.epub(self.dir / "s.epub"), []
        r = Receiver(self.books, 0, "127.0.0.1")
        self.assertTrue(r.start(got.append))
        self.addCleanup(r.stop)
        jpg = b"\xff\xd8\xff" + b"0" * 50
        self.assertEqual(self.send(r, src.read_bytes(), cover=jpg, title="../../Évil: name", author="X", uuid="u", format="epub"), 200)
        self.assertEqual(self.send(r, src.read_bytes(), cover=jpg, title="../../Évil: name", author="X", uuid="u", format="epub"), 200)
        b, = library.scan([self.books])                 # sending twice replaces, it does not copy
        self.assertEqual((b.title, b.author), ("../../Évil: name", "X"))
        self.assertEqual(b.path.parent, self.books)
        self.assertTrue(b.cover)
        self.assertEqual(self.send(r, b"MZ not a book", title="x", format="pdf"), 415)
        self.assertEqual(self.send(r, b"%PDF", title="x", format="exe"), 415)
        self.assertEqual(self.send(r, b"%PDF", title="x"), 400)
        for _ in range(10):
            self.assertEqual(self.send(r, b"%PDF", code="x", title="x", format="pdf"), 403)
        self.assertEqual(self.send(r, b"%PDF", title="x", format="pdf"), 429)
        self.assertFalse(list(self.books.glob(".*")))
        self.assertEqual(len(got), 2)


class Hardware(unittest.TestCase):
    def test_dial(self):
        d = controls.Dial(15)
        self.assertEqual([d.feed(a % 360) for a in (350, 354, 364.9, 365, 366, 364, 351, 349)], [0, 0, 0, 1, 0, 0, 0, -1])
        d = controls.Dial(15)
        self.assertEqual(sum(d.feed(a * 7 % 360) for a in range(0, 361)), 360 * 7 // 15)

    def test_battery(self):
        v = [controls.percent(x / 100) for x in range(300, 430)]
        self.assertEqual((v[0], v[-1]), (0, 100))
        self.assertEqual(v, sorted(v))

    def test_panel(self):
        try:
            import numpy  # noqa: F401
        except ImportError:
            self.skipTest("numpy is not installed")
        from PIL import Image
        from ereader import panel

        class Bus:                                       # behaves like the display board
            def __init__(self):
                self.log, self.out, self.mem, self.vcom = [], [], Image.new("L", (1872, 1404)), 0

            awake = True

            def reset(self): pass

            def send(self, pre, data):
                if pre == 0x6000:
                    self.log.append([struct.unpack(">H", data)[0]])
                    assert self.awake or self.log[-1][0] == panel.RUN, "the board is asleep and does not answer"
                    self.awake = self.log[-1][0] != panel.SLEEP
                    if self.log[-1][0] == panel.INFO:
                        self.out = [1872, 1404, 0x36E0, 0x12] + [0] * 16
                    if self.log[-1][0] == panel.REG_READ:
                        self.out = [0]
                elif len(data) == 2:
                    self.log[-1].append(struct.unpack(">H", data)[0])
                    if self.log[-1] == [panel.VCOM, 0]:
                        self.out = [self.vcom]
                else:
                    _, fmt, x, y, w, h = self.log[-1]
                    assert fmt == 0x20 and w % 4 == 0 and len(data) == w * h // 2, (fmt, w, h, len(data))
                    px = bytearray(w * h)
                    px[0::4] = bytes((v & 15) * 17 for v in data[1::2])
                    px[1::4] = bytes((v >> 4) * 17 for v in data[1::2])
                    px[2::4] = bytes((v & 15) * 17 for v in data[0::2])
                    px[3::4] = bytes((v >> 4) * 17 for v in data[0::2])
                    self.mem.paste(Image.frombytes("L", (w, h), bytes(px)), (x, y))

            def read(self, n):
                return tuple(self.out[:n])
        bus = Bus()
        p = panel.Panel(-1.53, bus=bus)
        self.assertIn([panel.VCOM, 1, 1530], bus.log)
        im = Image.linear_gradient("L").resize((W, H))
        p.show(im, "clean")
        same = im.rotate(90, expand=True).point(lambda v: (v >> 4) * 17)
        self.assertEqual(bus.mem.tobytes(), same.tobytes())
        im.paste(0, (101, 203, 333, 407))
        p.show(im, "fast")
        self.assertEqual(bus.log[-1][-1], panel.MODES["fast"])
        self.assertLess(bus.log[-1][3] * bus.log[-1][4], 60000)
        same = im.rotate(90, expand=True).point(lambda v: (v >> 4) * 17)
        self.assertEqual(bus.mem.tobytes(), same.tobytes())
        p.rest()
        p.rest()                                             # cover shown, then switched off: must not hang
        self.assertFalse(bus.awake)
        p.show(im, "page")
        self.assertTrue(bus.awake)
        with self.assertRaises(ValueError):
            panel.Panel(1.5, bus=bus)


if __name__ == "__main__":
    unittest.main()
