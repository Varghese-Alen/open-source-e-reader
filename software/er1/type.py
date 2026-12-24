"""Typography and drawing helpers. Same four typefaces as the website, on a fixed grid."""
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W, H = 1404, 1872            # portrait, 300 dots per inch
M = 84                       # outer margin
COL = (W - 2 * M) / 12       # twelve columns
INK, GREY, SOFT, RULE, PAPER = 0, 85, 119, 187, 255

FONTS = Path(__file__).parent / "fonts"
FACES = {
    "display": "NanumMyeongjo-Regular.ttf",
    "text": "Lato-Regular.ttf",
    "bold": "Lato-Bold.ttf",
    "italic": "Lato-Italic.ttf",
    "accent": "Arapey-Italic.ttf",
    "mono": "GeistMono.ttf",
}


@lru_cache(maxsize=64)
def font(face, size):
    f = ImageFont.truetype(str(FONTS / FACES[face]), size)
    if face == "mono":
        f.set_variation_by_axes([450])
    return f


@lru_cache(maxsize=30000)
def _pair(f, a, b):
    """width of letter a when b follows it"""
    return f.getlength(a + b) - f.getlength(b) if b else f.getlength(a)


def width(f, word):
    """width of a word from its letter pairs. Measuring whole words is far too slow for a chapter"""
    return sum(_pair(f, a, b) for a, b in zip(word, word[1:])) + _pair(f, word[-1], "") if word else 0.0


def col(n):
    """x position where column n (0 to 12) starts"""
    return round(M + n * COL)


def canvas():
    im = Image.new("L", (W, H), PAPER)
    return im, ImageDraw.Draw(im)


def fit(text, f, width):
    """shorten text with an ellipsis so that it fits the width"""
    if f.getlength(text) <= width:
        return text
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if f.getlength(text[:mid].rstrip() + "…") <= width:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo].rstrip(" ,.:;-") + "…"


def wrap(text, f, width, lines=None):
    """greedy line breaking; long words are split; extra lines become an ellipsis"""
    out, line = [], ""
    for word in text.split():
        while f.getlength(word) > width:
            if line:
                out.append(line)
                line = ""
            n = len(word)
            while n > 1 and f.getlength(word[:n]) > width:
                n -= 1
            out.append(word[:n])
            word = word[n:]
        trial = (line + " " + word).strip()
        if f.getlength(trial) <= width:
            line = trial
        else:
            out.append(line)
            line = word
    if line:
        out.append(line)
    if lines and len(out) > lines:
        out = out[: lines - 1] + [fit(" ".join(out[lines - 1:]), f, width)]
    return out


def label(d, xy, text, size=28, fill=GREY, anchor="ls", track=3):
    """small uppercase mono label with open tracking"""
    f, text = font("mono", size), text.upper()
    width = sum(f.getlength(c) for c in text) + track * max(0, len(text) - 1)
    x, y = xy
    if anchor[0] == "r":
        x -= width
    elif anchor[0] == "m":
        x -= width / 2
    for c in text:
        d.text((x, y), c, font=f, fill=fill, anchor="l" + anchor[1])
        x += f.getlength(c) + track
    return width


def rule(d, y, x0=M, x1=W - M, fill=INK, w=2):
    d.rectangle((x0, y, x1, y + w - 1), fill=fill)
