"""Text lost without a word: every letter Ketab read on a page should end up in the reader (body or footnote)
or in tidy's list of what it left out, with its reason. What is in neither was lost silently, by the OCR
cleanup, the footnote pass or a bug; this finds those pages. A page where Ketab read almost nothing though
the scan has ink on it is listed too: a picture, or text Ketab could not see.

Letters only: digits come and go with folios and footnote marks, spaces with the cleanup's word fixes.

tidy.py runs the same check on each rebuild and writes it into report.txt and report.tsv.
"""

from pathlib import Path

from PIL import Image

from job import LIB

LOST = 40, .03     # flag a page losing more than 40 letters and more than 3% of what Ketab read there
BLANK, INK = 30, .02   # fewer letters than this read from a scan with more ink than this


def letters(s: str) -> int:
    return sum(c.isalpha() for c in s)


def line_text(line: dict) -> str:
    return " ".join(w[0] for w in line["words"])


def ink(path: Path) -> float:
    im = Image.open(path).convert("L")
    im.thumbnail((400, 400))
    px = list(im.get_flattened_data()) if hasattr(im, "get_flattened_data") else list(im.getdata())
    return sum(v < 128 for v in px) / len(px)


def check(raw: dict, book: dict, gone: list) -> dict:
    """Per page: letters Ketab read, kept, left out by a rule, and lost. Returns lost pages and blank reads."""
    read = {p["n"]: sum(letters(line_text(l)) for l in p["lines"]) for p in raw["pages"]}
    left = dict.fromkeys(read, 0)
    for pg, _rule, t in gone:
        left[pg] += letters(t)
    kept = dict.fromkeys(read, 0)
    for p in book["pages"]:
        kept[p["n"]] = (sum(letters(line_text(l)) for l in p["lines"])
                        + sum(letters(h) for h in p.get("head", []))
                        + sum(letters(n["t"]) for n in p.get("notes") or []))
    lost = []
    for n, r in read.items():
        x = r - left[n] - kept[n]
        if x > LOST[0] and x > LOST[1] * r:
            lost.append(dict(n=n, read=r, kept=kept[n], left=left[n], lost=x))
    shown = {p["n"] for p in book["pages"]}
    first, last = (min(shown), max(shown)) if shown else (0, -1)
    blank = []
    for p in raw["pages"]:
        if first <= p["n"] <= last and read[p["n"]] < BLANK:
            img = LIB / raw["id"] / p["img"]
            k = ink(img) if img.exists() else 0
            if k > INK:
                blank.append(dict(n=p["n"], read=read[p["n"]], ink=round(k, 3)))
    total = sum(read.values())
    return dict(read=total, lost=sum(x["lost"] for x in lost), pages=lost, blank=blank)


def report_lines(c: dict) -> list[str]:
    out = [f"text lost silently: {len(c['pages'])} pages, {c['lost']} letters of {c['read']} read"
           + (" (listed below)" if c["pages"] else "")]
    out += [f"  p{x['n']:<4} lost {x['lost']} of {x['read']} letters (kept {x['kept']}, left out by a rule {x['left']})"
            for x in c["pages"]]
    if c["blank"]:
        out.append(f"pages with ink where Ketab read almost nothing: {len(c['blank'])} (a picture, or text it missed)")
        out += [f"  p{x['n']:<4} {x['read']} letters read, ink {x['ink']:.1%}" for x in c["blank"]]
    return out
