"""Page scans as small and fast as they can be: black and white (1 bit), lossless WebP, about 28 KB a
page against 280 KB for the colour JPEGs. Also writes book.json compactly (words as [text, x0, x1]).
"""

import json
from pathlib import Path

import numpy as np
from PIL import Image

COVER_W = 360  # the shelf shows covers about 150 css px wide; 2x for retina


def bilevel(gray: Image.Image) -> Image.Image:
    a = np.asarray(gray.convert("L"))
    h = np.bincount(a.ravel(), minlength=256).astype(float)
    p = h / h.sum()
    w, m = np.cumsum(p), np.cumsum(p * np.arange(256))
    t = int(np.argmax((m[-1] * w - m) ** 2 / (w * (1 - w) + 1e-12)))  # Otsu
    return Image.fromarray(np.where(a > t, 255, 0).astype(np.uint8))


def save_page(img: Image.Image, path: Path) -> None:
    bilevel(img).save(path, "webp", lossless=True, quality=100, method=6)


def save_cover(img: Image.Image, path: Path) -> None:
    img = img.convert("RGB")
    img.thumbnail((COVER_W, COVER_W * 2), Image.LANCZOS)
    img.save(path, quality=72, optimize=True, progressive=True)


def compact(book: dict) -> str:
    r = lambda v: round(v)
    for pg in book["pages"]:
        for l in pg["lines"]:
            l["box"] = [r(v) for v in l["box"]]
            l["words"] = [[w["t"], r(w["x0"]), r(w["x1"])] if isinstance(w, dict) else w for w in l["words"]]
            if not l.get("f"):
                l.pop("f", None)
    return json.dumps(book, ensure_ascii=False, separators=(",", ":"))
