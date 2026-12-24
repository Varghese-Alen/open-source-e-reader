"""The part that prepares and sends one book. Has no windows, so it can be tested alone."""
import base64
import http.client
import json
import os
import subprocess
from urllib.parse import urlsplit

DIRECT = ("EPUB", "PDF")
CONVERT = ("AZW3", "MOBI", "AZW", "KFX", "FB2", "DOCX", "ODT", "HTMLZ", "RTF", "TXT", "LIT", "PRC")


def choose(formats):
    """best format to send, and whether it must be converted first"""
    have = [f.upper() for f in formats]
    for f in DIRECT:
        if f in have:
            return f, False
    for f in CONVERT:
        if f in have:
            return f, True
    return None, False


def convert(source, target):
    from calibre.utils.ipc.launch import exe_path
    exe = exe_path("ebook-convert")
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    p = subprocess.run([exe, source, target, "--output-profile", "generic_eink_hd"], capture_output=True, creationflags=flags, timeout=1800)
    if p.returncode or not os.path.isfile(target):
        raise ValueError("Calibre could not convert this book")


class Joined:
    """cover and book as one stream, so a large book is never held in memory"""

    def __init__(self, first, f, step=lambda done: None):
        self.first, self.f, self.done, self.step = first, f, 0, step

    def read(self, n=65536):
        if self.first:
            out, self.first = self.first[:n], self.first[n:]
        else:
            out = self.f.read(n)
        self.done += len(out)
        self.step(self.done)
        return out


def send(address, code, path, meta, cover=b"", step=lambda part: None):
    """returns the reader's answer; raises ValueError with a readable reason"""
    u = urlsplit(address if "//" in address else "http://" + address)
    if u.scheme != "http" or not u.hostname:
        raise ValueError("The address should look like http://192.168.1.24:8080")
    cover = cover if cover[:3] == b"\xff\xd8\xff" else b""
    size = os.path.getsize(path) + len(cover)
    head = {"Content-Length": str(size), "X-Cover-Length": str(len(cover)), "X-Code": "".join(code.split()),
            "X-Meta": base64.b64encode(json.dumps(meta).encode("utf-8")).decode("ascii")}
    link = http.client.HTTPConnection(u.hostname, u.port or 8080, timeout=60)
    try:
        with open(path, "rb") as f:
            link.request("POST", "/book", Joined(cover, f, lambda d: step(d / size)), head)
            r = link.getresponse()
            text = json.loads(r.read().decode("utf-8")).get("message", "")
    except (OSError, http.client.HTTPException, ValueError) as e:
        raise ValueError("The reader did not answer. Is its Send books page open?") from e
    finally:
        link.close()
    if r.status != 200:
        raise ValueError("The reader said: " + text)
    return text
