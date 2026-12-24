"""Finds books. A folder may be a Calibre library (it has metadata.db) or just a pile of files."""
import hashlib
import json
import os
import re
import sqlite3
import threading
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path

FORMATS = ("epub", "pdf")          # best one first


@dataclass
class Book:
    id: str
    path: Path
    title: str
    author: str = ""
    cover: Path | None = None
    format: str = field(default="")

    def __post_init__(self):
        self.format = self.path.suffix.lower().lstrip(".")


def book_id(key):
    return hashlib.sha1(str(key).encode("utf-8")).hexdigest()[:16]


def _calibre(root):
    """reads a Calibre library without ever writing to it"""
    uri = (root / "metadata.db").resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        rows = db.execute(
            """select b.id, b.uuid, b.title, b.path, b.has_cover,
                      (select group_concat(name, ' & ') from
                        (select a.name from authors a join books_authors_link l on l.author = a.id
                         where l.book = b.id order by l.id))
               from books b order by b.sort collate nocase""").fetchall()
        files = {}
        for book, fmt, name in db.execute("select book, format, name from data"):
            files.setdefault(book, {})[fmt.lower()] = name
    for n, uuid, title, path, has_cover, author in rows:
        for fmt in FORMATS:
            f = root / path / f"{files.get(n, {}).get(fmt, '')}.{fmt}"
            if fmt in files.get(n, {}) and f.is_file():
                cover = root / path / "cover.jpg"
                yield Book(book_id(uuid or f), f, title, (author or "").replace("|", ","),
                           cover if has_cover and cover.is_file() else None)
                break


def tidy(name):
    """turns a file name into a readable title"""
    name = re.sub(r"_ ", ": ", name)
    name = re.sub(r"[_\s]+", " ", name)
    return name.strip(" -.,")


def _folder(root):
    for dirpath, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        for name in sorted(names):
            p = Path(dirpath) / name
            if name.startswith(".") or p.suffix.lower().lstrip(".") not in FORMATS:
                continue
            title, author, uid = tidy(p.stem), "", p.relative_to(root).as_posix()
            side = p.with_suffix(".json")
            if side.is_file():                      # written by the Calibre plugin or the upload page
                try:
                    m = json.loads(side.read_text("utf-8"))
                    title, author = str(m.get("title") or title), str(m.get("author") or "")
                    uid = str(m.get("uuid") or uid)
                except (ValueError, OSError, AttributeError):
                    pass
            cover = p.with_suffix(".jpg")
            yield Book(book_id(uid), p, title, author, cover if cover.is_file() else None)


def scan(folders):
    seen, out = set(), []
    for root in map(Path, folders):
        if not root.is_dir():
            continue
        for b in (_calibre if (root / "metadata.db").is_file() else _folder)(root):
            if b.id not in seen:
                seen.add(b.id)
                out.append(b)
    return sorted(out, key=lambda b: b.title.casefold())


class State:
    """reading places, bookmarks and settings in one small file, written safely"""
    DEFAULT = {"places": {}, "settings": {"text": 2, "contrast": 1, "view": "page"}, "last": None}

    def __init__(self, path):
        self.path, self.lock = Path(path), threading.Lock()
        self.data = json.loads(json.dumps(self.DEFAULT))
        try:
            saved = json.loads(self.path.read_text("utf-8"))
            self.data["settings"].update(saved.get("settings", {}))
            self.data["places"], self.data["last"] = saved.get("places", {}), saved.get("last")
        except (OSError, ValueError, AttributeError, TypeError):
            pass

    @property
    def settings(self):
        return self.data["settings"]

    def place(self, book_id):
        return self.data["places"].setdefault(book_id, {"at": None, "done": 0.0, "marks": []})

    def recent(self):
        p = self.data["places"]
        return sorted((k for k in p if p[k].get("opened")), key=lambda k: -p[k]["opened"])

    def save(self):
        with self.lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=1)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
