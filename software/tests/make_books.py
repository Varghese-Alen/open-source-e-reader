"""Builds small books for tests and pictures, so no real book is needed."""
import sqlite3
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw

from ereader.type import W, H, font, wrap, label

LOREM = ("A page is a machine for reading. It has a width, a height and a quiet space around the text. Good proportions let the eye travel "
         "without effort, and a steady rhythm of lines keeps it on course. ") * 3


def cover(title, author, size=(900, 1200), dark=True, art="circle"):
    im = Image.new("L", size, 20 if dark else 235)
    d = ImageDraw.Draw(im)
    w, h = size
    if art == "robot":                          # a plain head: face, two eyes, mouth, antenna
        d.rectangle((w * .59, h * .30, w * .61, h * .42), fill=200)
        d.ellipse((w * .565, h * .265, w * .635, h * .3175), fill=235)
        d.rounded_rectangle((w * .30, h * .40, w * .90, h * .84), 70, fill=200)
        for x, r in ((.45, 62), (.75, 62)):
            d.ellipse((w * x - r, h * .54 - r, w * x + r, h * .54 + r), fill=20)
        d.ellipse((w * .75 - 20, h * .54 - 20, w * .75 + 20, h * .54 + 20), fill=235)
        for i in range(5):
            d.rectangle((w * .42 + i * w * .0775, h * .69, w * .42 + i * w * .0775 + 10, h * .77), fill=20)
    else:
        d.ellipse((w * .28, h * .42, w * 1.12, h * 1.05), fill=200 if dark else 60)
        for i in range(7):
            d.rectangle((60, h * .5 + i * 34, w * .34, h * .5 + i * 34 + 6), fill=235 if dark else 30)
    for i, t in enumerate(wrap(title, font("display", 96), w - 120)):
        d.text((56, 170 + i * 112), t, font=font("display", 96), fill=240 if dark else 16, anchor="ls")
    d.text((60, h - 60), author, font=font("accent", 50), fill=240 if dark else 16, anchor="ls")
    return im


def epub(path, title="Notes on the Page", author="A. Reader", chapters=4, with_cover=True, art="circle"):
    path = Path(path)
    items = "".join(f'<item id="c{i}" href="text/c{i}.xhtml" media-type="application/xhtml+xml"/>' for i in range(chapters))
    spine = "".join(f'<itemref idref="c{i}"/>' for i in range(chapters))
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("mimetype", "application/epub+zip")
        z.writestr("META-INF/container.xml", '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container" version="1.0"><rootfiles><rootfile full-path="OPS/book.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        z.writestr("OPS/book.opf", f'<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="u"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="u">test-{title}</dc:identifier><dc:title>{title}</dc:title><dc:creator>{author}</dc:creator><dc:language>en</dc:language><meta property="dcterms:modified">2026-01-01T00:00:00Z</meta></metadata><manifest>{items}<item id="nav" href="nav.xhtml" properties="nav" media-type="application/xhtml+xml"/>'
                   + ('<item id="cov" href="cover.png" properties="cover-image" media-type="image/png"/>' if with_cover else "") + f'<item id="pic" href="pic.png" media-type="image/png"/></manifest><spine>{spine}</spine></package>')
        z.writestr("OPS/nav.xhtml", '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"><head><title>Contents</title></head><body><nav epub:type="toc"><ol>'
                   + "".join(f'<li><a href="text/c{i}.xhtml">Chapter {i + 1}</a><ol><li><a href="text/c{i}.xhtml#s">Second part</a></li></ol></li>' for i in range(chapters)) + '</ol></nav></body></html>')
        for i in range(chapters):
            body = "".join(f"<p>{LOREM}<i>Italic words</i>, <b>bold words</b> and joined<b>words</b>.</p>" for _ in range(4))
            z.writestr(f"OPS/text/c{i}.xhtml", f'<?xml version="1.0" encoding="utf-8"?><html xmlns="http://www.w3.org/1999/xhtml"><head><title>x</title></head><body><h1>Chapter {i + 1}: proportion</h1>{body}<h2 id="s">Second part</h2><blockquote><p>{LOREM}</p></blockquote><ol><li>First</li><li>Second</li></ol><img src="../pic.png" alt=""/><pre>a = 1\n  b = 2</pre><p>{"x" * 300}</p><p>{LOREM}</p></body></html>')
        for name, im in (("pic.png", cover("Figure", "", (600, 420), False)), ("cover.png", cover(title, author, art=art))):
            if name == "pic.png" or with_cover:
                with z.open("OPS/" + name, "w") as f:
                    im.save(f, "PNG")
    return path


def pdf(path, pages=6, title="Printed Matter"):
    ims = []
    for n in range(pages):
        im = Image.new("L", (1240, 1754), 255)
        d = ImageDraw.Draw(im)
        if n == 0:
            im = cover(title, "B. Setter", (1240, 1754), False)
        else:
            d.text((200, 330), f"{n}  A plain page", font=font("display", 60), fill=0, anchor="ls")
            for i, t in enumerate(wrap(LOREM * 3, font("text", 30), 840, 24)):
                d.text((200, 420 + i * 46), t, font=font("text", 30), fill=0, anchor="ls")
        ims.append(im)
    ims[0].save(path, "PDF", save_all=True, append_images=ims[1:], resolution=150)
    return Path(path)


def calibre_library(root):
    """the few tables of a Calibre library that the reader uses"""
    root = Path(root)
    folder = root / "A. Reader" / "Notes on the Page (1)"
    folder.mkdir(parents=True)
    epub(folder / "Notes - A. Reader.epub")
    cover("Notes on the Page", "A. Reader").save(folder / "cover.jpg")
    db = sqlite3.connect(root / "metadata.db")
    db.executescript("""create table books(id integer primary key, title text, sort text, path text, uuid text, has_cover bool);
        create table authors(id integer primary key, name text); create table books_authors_link(id integer primary key, book int, author int);
        create table data(id integer primary key, book int, format text, name text);
        insert into books values(1,'Notes on the Page','Notes on the Page','A. Reader/Notes on the Page (1)','u-1',1);
        insert into books values(2,'Gone','Gone','A. Reader/Gone (2)','u-2',0);
        insert into authors values(1,'A. Reader'),(2,'Second| Name'); insert into books_authors_link values(1,1,1),(2,1,2),(3,2,1);
        insert into data values(1,1,'EPUB','Notes - A. Reader'),(2,2,'PDF','Gone');""")
    db.commit()
    db.close()
    return root
