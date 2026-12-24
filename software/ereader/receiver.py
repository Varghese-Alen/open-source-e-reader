"""Receives books over the home network. Runs only while the Send books page is open."""
import base64
import hashlib
import json
import os
import re
import secrets
import shutil
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

LIMIT = 600 * 1024 * 1024
MAGIC = {"pdf": b"%PDF", "epub": b"PK\x03\x04"}

PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>E-Reader</title><style>
:root{--bg:#F2EADC;--ink:#101211;--soft:#5F5649;--rule:#CFC0A6;--plum:#48252F;color-scheme:light dark}
@media(prefers-color-scheme:dark){:root{--bg:#101211;--ink:#E7D4BB;--soft:#9A8C74;--rule:#3B3A30;--plum:#E7D4BB}}
body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.5 Lato,"Helvetica Neue",Helvetica,Arial,sans-serif}
main{max-width:640px;margin:0 auto;padding:48px 24px}h1{font:400 56px/1.1 "Nanum Myeongjo",Georgia,serif;margin:0 0 24px;border-bottom:2px solid;padding-bottom:20px}
label{display:block;margin:28px 0 8px;color:var(--soft);font-size:14px}input{font:inherit;color:inherit;background:none;border:1px solid var(--rule);padding:14px;width:100%;box-sizing:border-box}
#code{font:32px "Geist Mono",Consolas,monospace;letter-spacing:.3em}button{margin-top:28px;font:inherit;font-weight:700;background:var(--plum);color:var(--bg);border:0;padding:16px 32px;cursor:pointer}
button:disabled{opacity:.5}li{padding:10px 0;border-bottom:1px solid var(--rule)}ul{list-style:none;padding:0}:focus-visible{outline:3px solid var(--plum);outline-offset:3px}</style>
<main><h1>Send books</h1><form><label for="code">Code shown on the reader</label><input id="code" inputmode="numeric" maxlength="7" autocomplete="off" required>
<label for="files">PDF or EPUB files</label><input id="files" type="file" accept=".pdf,.epub" multiple required><button>Send</button></form><ul id="log" aria-live="polite"></ul></main>
<script>
const f=document.forms[0],log=document.getElementById('log'),b=f.querySelector('button');
f.onsubmit=async e=>{e.preventDefault();b.disabled=true;
 for(const x of document.getElementById('files').files){const li=log.appendChild(document.createElement('li'));li.textContent=x.name+': sending';
  const m={title:x.name.replace(/\\.[^.]+$/,''),format:x.name.split('.').pop().toLowerCase()};
  try{const r=await fetch('/book',{method:'POST',headers:{'X-Code':document.getElementById("code").value.replace(/\\s/g,""),'X-Meta':btoa(String.fromCharCode(...new TextEncoder().encode(JSON.stringify(m))))},body:x});
   li.textContent=x.name+': '+(await r.json()).message}catch(err){li.textContent=x.name+': the reader did not answer'}}
 b.disabled=false}
</script></html>"""


def my_address():
    """the address of this machine on the home network; nothing is sent"""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
        except OSError:
            return None


class Receiver:
    def __init__(self, folder, port=8080, host=None):
        self.folder, self.port, self.host = Path(folder), port, host
        self.server, self.code, self.address, self.wrong = None, "", "", 0
        self.lock = threading.Lock()

    def start(self, arrived):
        self.stop()
        host = self.host or my_address()
        if not host:
            return False
        self.code, self.wrong = f"{secrets.randbelow(10 ** 6):06d}", 0
        outer = self

        class Handler(BaseHTTPRequestHandler):
            timeout = 60

            def log_message(self, *a):
                pass

            def reply(self, status, body, kind="application/json"):
                data = body.encode() if isinstance(body, str) else json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", kind + "; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(data)
                self.close_connection = True

            def do_GET(self):
                self.reply(200, PAGE, "text/html") if self.path == "/" else self.reply(404, {"message": "not found"})

            def do_POST(self):
                try:
                    status, message = outer.take(self, arrived)
                except (ValueError, KeyError, TypeError, AttributeError):
                    status, message = 400, "the request was not understood"
                except OSError:
                    status, message = 507, "the reader could not store the book"
                self.reply(status, {"message": message})
        try:
            self.server = ThreadingHTTPServer((host, self.port), Handler)
        except OSError:
            return False
        self.server.daemon_threads = True
        self.address = f"http://{host}:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return True

    def stop(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None

    def take(self, req, arrived):
        if req.path != "/book":
            return 404, "not found"
        with self.lock:
            if self.wrong >= 10:
                return 429, "too many wrong codes; open the page on the reader again"
            if not secrets.compare_digest(req.headers.get("X-Code", "").encode(), self.code.encode()):
                self.wrong += 1
                return 403, "wrong code"
        size = int(req.headers["Content-Length"])
        extra = int(req.headers.get("X-Cover-Length", 0))
        if not 0 <= extra <= 20 * 1024 * 1024 or not extra < size <= LIMIT:
            return 413, "this file is too large or empty"
        meta = json.loads(base64.b64decode(req.headers["X-Meta"], validate=True).decode("utf-8"))
        fmt = meta["format"]
        if fmt not in MAGIC:
            return 415, "only PDF and EPUB are supported"
        self.folder.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(self.folder).free < size + 200 * 1024 * 1024:
            return 507, "the reader is full"
        title = str(meta.get("title") or "Untitled")[:300]
        uid = str(meta.get("uuid") or hashlib.sha1(title.encode()).hexdigest())[:80]
        stem = re.sub(r"[^\w\- ]+", "", title).strip()[:60] or "book"
        stem = f"{stem} {hashlib.sha1(uid.encode()).hexdigest()[:8]}"
        part = self.folder / f".{secrets.token_hex(6)}.part"
        try:
            cover = self.pull(req.rfile, extra)
            left, first = size - extra, b""
            with open(part, "wb") as f:
                while left:
                    block = req.rfile.read(min(left, 1 << 18))
                    if not block:
                        return 400, "the connection was cut"
                    first = first or block[:4]
                    f.write(block)
                    left -= len(block)
                f.flush()
                os.fsync(f.fileno())
            if first[:4] != MAGIC[fmt]:
                return 415, "this is not a real " + fmt.upper() + " file"
            if cover[:3] == b"\xff\xd8\xff":
                (self.folder / f"{stem}.jpg").write_bytes(cover)
            (self.folder / f"{stem}.json").write_text(json.dumps(
                {"title": title, "author": str(meta.get("author") or "")[:300], "uuid": uid}, ensure_ascii=False), "utf-8")
            os.replace(part, self.folder / f"{stem}.{fmt}")
        finally:
            part.unlink(missing_ok=True)
        arrived(title)
        return 200, "stored"

    @staticmethod
    def pull(f, n):
        data = f.read(n) if n else b""
        if len(data) != n:
            raise ValueError("short")
        return data
