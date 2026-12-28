"""Cut lines out of the scans, one under another, to check a reading by eye.
usage: look.py OUT.png BOOK PAGE TEXT [BOOK PAGE TEXT ...]      TEXT: a line number in raw.json, or words on the line"""
import json
import sys

from PIL import Image, ImageDraw

from job import LIB

W = 1500
text = lambda l: " ".join(w[0] for w in l["words"])


def line_of(book: str, page: int, what: str):
    raw = {p["n"]: p for p in json.loads((LIB / book / "raw.json").read_text(encoding="utf-8"))["pages"]}[page]
    if what.isdigit():
        return raw, raw["lines"][int(what)]
    hit = next((l for l in raw["lines"] if what in text(l)), None)
    if hit is None and (LIB / book / "book.json").exists():  # words as corrected: find the line, then its place
        done = {p["n"]: p for p in json.loads((LIB / book / "book.json").read_text(encoding="utf-8"))["pages"]}
        l = next((l for l in done.get(page, {"lines": []})["lines"] if what in text(l)), None)
        hit = l and min(raw["lines"], key=lambda r: abs(r["box"][1] - l["box"][1]) + abs(r["box"][0] - l["box"][0]))
    if hit is None:
        sys.exit(f"{book} p{page}: no line with {what!r}")
    return raw, hit


out, rest, tiles = sys.argv[1], sys.argv[2:], []
for book, page, what in zip(rest[::3], rest[1::3], rest[2::3]):
    raw, l = line_of(book, int(page), what)
    x0, y0, x1, y1 = l["box"]
    im = Image.open(LIB / book / raw["img"]).convert("L")
    c = im.crop((max(0, x0 - 15), max(0, y0 - 8), min(im.width, x1 + 15), min(im.height, y1 + 8)))
    k = min(1.6, (W - 200) / c.width)
    c = c.resize((round(c.width * k), round(c.height * k)), Image.LANCZOS)
    t = Image.new("L", (W, c.height + 4), 255)
    t.paste(c, (W - c.width, 0))
    ImageDraw.Draw(t).text((4, 10), f"{book} {page}/{raw['lines'].index(l)}", fill=0)
    tiles.append(t)
    print(book, page, raw["lines"].index(l), text(l))
sheet, y = Image.new("L", (W, sum(t.height for t in tiles)), 255), 0
for t in tiles:
    sheet.paste(t, (0, y))
    y += t.height
sheet.save(out)
