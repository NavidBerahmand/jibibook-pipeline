"""A first draft of a new book's entry in front.json, for checking by hand against the scans.

It writes draft/<id>.json and draft/<id>.png (the scans it rests on: the front and back pages, and the first page of
every chapter it found). Nothing it writes reaches the site: check the draft by hand, put it into front.json, run
tidy.py again. It misses prefaces whose heading page was dropped, and takes sub-headings for chapters.
Run tidy.py first, with no entry for the book in front.json yet.

What it guesses:
  drop      front and back pages with a list of the publisher's books, an imprint, a printed contents, a price
  chapters  a page whose text starts well below the usual top (a chapter opening), with the heading on it if any
  imprint   lines from the first pages naming the publisher, the place, the edition and the year

usage: draft.py [ID ...]
"""

import json
import re
import statistics
import sys
from pathlib import Path

from job import DRAFT as OUT, LIB, ids

# A front or back page that is not the text.
NOT_TEXT = re.compile(r"منتشر\s*(کرده|شده|می‌شود)|منتشرکرده|از همین (نویسنده|مترجم)|آثار دیگر|فهرست|حق\s*(چاپ|طبع)|"
                      r"شابک|ISBN|فیپا|کتابخانه(ٔ|ی)?\s*ملی|چاپخانه|لیتوگرافی|تیراژ|نسخه|بها\s*:|ریال|تومان|"
                      r"جاپخانه|سخن ناشر|یادداشت ناشر|انتشارات|wordpress|telegram")
EDITION = re.compile(r"چاپ\s*(اول|دوم|سوم|چهارم|پنجم|ششم|هفتم|هشتم|نهم|دهم|[^\s]*م)\b")
YEAR = re.compile(r"[۱1][۲۳2-3][۰-۹0-9]{2}|[۲2][۵5][۰-۹0-9]{2}")
EDGE = 14  # pages from either end where front and back matter can be


def text(line: dict) -> str:
    return " ".join(w[0] if isinstance(w, list) else w["t"] for w in line["words"])


def draft(book_id: str) -> dict:
    book = json.loads((LIB / book_id / "book.json").read_text(encoding="utf-8"))
    raw = json.loads((LIB / book_id / "raw.json").read_text(encoding="utf-8"))
    pages = [p for p in book["pages"] if p["lines"]]
    first, last = pages[0]["n"], pages[-1]["n"]

    drop = []
    for p in pages:
        if p["n"] - first >= EDGE and last - p["n"] >= EDGE:
            continue
        body = " ".join(text(l) for l in p["lines"])
        hits = {m.group(0) for m in NOT_TEXT.finditer(body)}
        short = sum(len(text(l)) < 25 for l in p["lines"]) / len(p["lines"])
        if len(hits) >= 2 or (hits and len(p["lines"]) < 10) or (len(p["lines"]) >= 6 and short > .7):
            drop.append(p["n"])
    # The text ends at its «پایان»: whatever follows is the publisher's.
    for p in pages[-EDGE:]:
        if any(re.fullmatch(r"\W*پایان\W*", text(l)) for l in p["lines"]):
            drop = [n for n in drop if n <= p["n"]] + [q["n"] for q in pages if q["n"] > p["n"]]

    tops = statistics.median(p["lines"][0]["box"][1] for p in pages)
    pitch = statistics.median(q["lines"][i + 1]["box"][1] - q["lines"][i]["box"][1]
                              for q in pages for i in range(len(q["lines"]) - 1))
    short = lambda l: len(text(l)) < 40
    chapters, after_head = [], False
    for p in pages:
        if p["n"] in drop:
            continue
        ls, y, h = p["lines"], p["lines"][0]["box"][1], p["h"]
        follows, after_head = after_head, False
        # A heading on a page of its own: the text starts on the next page, low, and that page is no chapter.
        if len(ls) <= 3 and all(short(l) for l in ls):
            chapters.append({"p": p["n"], "t": text(ls[0]), **({"k": 2} if len(ls) > 1 else {})})
            after_head = True
            continue
        # A heading over the text: one or two short lines with a wide gap under them.
        k = next((k for k in (1, 2) if all(short(l) for l in ls[:k]) and len(ls) > k
                  and ls[k]["box"][1] - ls[k - 1]["box"][1] > 1.8 * pitch), 0)
        if k:
            chapters.append({"p": p["n"], "t": text(ls[0]), **({"k": 2} if k == 2 else {})})
        elif y > tops + .12 * h and not follows:
            chapters.append({"p": p["n"]})
    # A running head is set the same on every other page: a "heading" seen on many pages is one, not a chapter.
    seen = {}
    for c in chapters:
        seen[c.get("t")] = seen.get(c.get("t"), 0) + 1
    cut = [[c["p"], c["t"]] for c in chapters if c.get("t") and seen[c["t"]] > 3]
    chapters = [c for c in chapters if not (c.get("t") and seen[c["t"]] > 3)]
    # Where chapters have headings, a page starting low without one is the page after a heading, not a chapter.
    # (a page starting low with no titled chapter just before it is still one: its number may have been lost)
    if sum("t" in c for c in chapters) >= 3:
        titled = [c["p"] for c in chapters if "t" in c]
        chapters = [c for c in chapters if "t" in c or not any(0 < c["p"] - t <= 3 for t in titled)]
    # Nothing comes before the text: every page before the first chapter is front matter.
    # (only near the start: a first chapter found far in means the earlier headings were missed, not front matter)
    if chapters and chapters[0]["p"] - first < EDGE:
        drop = sorted({*drop, *(p["n"] for p in pages if p["n"] < chapters[0]["p"])})

    imprint_lines = []
    for p in raw["pages"][:10] + raw["pages"][-3:]:
        for l in p["lines"]:
            t = text(l)
            if EDITION.search(t) or YEAR.search(t) or "انتشارات" in t or "تهران" in t:
                imprint_lines.append(f"p{p['n']}: {t}")
    mark = {} if any("t" in c for c in chapters) else {"mark": "num"}
    return {"drop": drop, "cut": cut, **mark, "chapters": chapters, "imprint": {}, "_imprint_lines": imprint_lines,
            "_pages": [first, last]}


def sheet(book_id: str, d: dict) -> Path:
    from PIL import Image, ImageDraw
    ns = sorted({*range(d["_pages"][0], d["_pages"][0] + 8), *range(d["_pages"][1] - 5, d["_pages"][1] + 1),
                 *d["drop"], *(c["p"] for c in d["chapters"])})
    tiles = []
    for n in ns:
        f = LIB / book_id / "pages" / f"p{n:03d}.webp"
        if not f.exists():
            continue
        im = Image.open(f).convert("L")
        im.thumbnail((200, 300))
        t = Image.new("L", (210, 320), 255)
        t.paste(im, (5, 18))
        tag = "drop" if n in d["drop"] else "ch" if any(c["p"] == n for c in d["chapters"]) else ""
        ImageDraw.Draw(t).text((5, 2), f"p{n} {tag}", fill=0)
        tiles.append(t)
    cols = 10
    out = Image.new("L", (210 * cols, 320 * ((len(tiles) + cols - 1) // cols)), 200)
    for i, t in enumerate(tiles):
        out.paste(t, ((i % cols) * 210, (i // cols) * 320))
    path = OUT / f"{book_id}.png"
    out.save(path)
    return path


def run(book_id: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    d = draft(book_id)
    path = OUT / f"{book_id}.json"
    path.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{path.name}: {len(d['drop'])} pages to drop, {len(d['chapters'])} chapters; scans: {sheet(book_id, d).name}", flush=True)


if __name__ == "__main__":
    for i in ids(sys.argv[1:]):
        run(i)
