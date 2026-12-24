"""Packs the plugin for Calibre.   python calibre_plugin/build.py <output.zip>"""
import io
import sys
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).parent
im = Image.new("RGBA", (512, 512))
d = ImageDraw.Draw(im)
d.rounded_rectangle((96, 16, 416, 496), 28, "#D9BF98")
d.rectangle((124, 44, 388, 372), "#F6F2EA")
d.ellipse((290, 394, 372, 476), "#23241F")
for i, c in enumerate(("#5A2430", "#23241F", "#23241F")):
    d.ellipse((124 + i * 50, 418, 158 + i * 50, 452), c)
b = io.BytesIO()
im.resize((128, 128), Image.LANCZOS).save(b, "PNG")
with zipfile.ZipFile(sys.argv[1], "w", zipfile.ZIP_DEFLATED) as z:
    for n in ("__init__.py", "action.py", "sender.py", "plugin-import-name-ereader.txt"):
        z.write(HERE / n, n)
    z.writestr("icon.png", b.getvalue())
