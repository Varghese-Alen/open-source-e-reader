"""Draws every screen of the reader. I, Robot is only a title and author here: the cover is our own drawing and the page text is sample text. The other books are made up.   python tests/make_screens.py <folder>"""
import sys
import tempfile
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parents[1]), str(Path(__file__).parent)]
import make_books as make  # noqa: E402
from ereader.app import App  # noqa: E402
from ereader.library import State  # noqa: E402

TITLES = [("I, Robot", "Isaac Asimov"), ("Grid and Measure", "Jonas Weil"), ("A Field Guide to Small Motors", "R. Thomas"), ("Notes on Proportion", "Mira Sen"),
          ("Heat, Work and Weather", "L. Okafor"), ("Learning to See Structure", "Ada Brandt"), ("Letters from a Workshop", "P. Mathew"), ("Rivers and Pressure", "Tomas Lind"),
          ("The Shape of a Bearing", "K. Arai"), ("Plain Words", "Ines Falk"), ("Materials You Can Print", "S. Joseph")]


class Desk:                         # stands in for the wireless receiver
    address, code = "http://192.168.1.24:8080", "482173"

    def start(self, arrived):
        return True

    def stop(self):
        pass


def main(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        (t / "Books").mkdir()
        for i, (title, author) in enumerate(TITLES):
            make.epub(t / "Books" / f"{i}.epub", title, author, 6, art="robot" if i == 0 else "circle")
            (t / "Books" / f"{i}.json").write_text(f'{{"title": "{title}", "author": "{author}", "uuid": "{i}"}}', "utf-8")
        make.pdf(t / "Books" / "printed.pdf")
        a = App([t / "Books"], State(t / "state.json"), battery=lambda: 82, receiver=Desk())
        for i, d in ((3, .41), (5, .08), (8, 1.0)):
            a.state.place(next(b.id for b in a.books if b.title == TITLES[i][0]))["done"] = d

        def go(name, *keys):
            for k in keys:
                a.key(k)
            a.draw().save(out / f"{name}.png")
        a.pick = [b.title for b in a.books].index("I, Robot")
        go("read", "select", *["next"] * 9)
        go("menu", "select", "down", "down")
        go("text", *["down"] * 2, "select", "back", "next")
        go("contents", "select", "select")
        go("goto", "back", "down", "select", "next", "down", "down")
        go("cover", "back", "back", "power")
        go("library", "power", "back", "down", "down", "down")
        go("send", "back", "down", "select")
        a.key("back")
        a.pick = 1 + [b.title for b in a.books].index("printed")          # the first line is the open book
        go("pdf", "select", "next", "next")
        a.shut()


if __name__ == "__main__":
    main(sys.argv[1])
