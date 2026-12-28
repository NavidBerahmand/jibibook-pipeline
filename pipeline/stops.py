"""Ketab often ends a line with a full stop that is not in print. Look at the ink: a stop is a small blob of its own,
on the baseline, at the left end of the line. Lines ending in "." without one lose it; nothing else is changed.
usage: stops.py [ID ...]"""
import json
import re
import sys

import cv2
import numpy as np
from PIL import Image

from job import LIB, ids


SIZE, FILL, UP, DOWN = .23, .5, .2, .3


def has_stop(gray, box, size=SIZE, fill=FILL, up=UP, down=DOWN) -> bool:
    x0, y0, x1, y1 = box
    h = y1 - y0
    a = gray[max(0, y0):y1, max(0, x0 - int(.45 * h)):x1] < 128
    n, _, st, _ = cv2.connectedComponentsWithStats(a.astype(np.uint8), connectivity=8)
    parts = [tuple(int(v) for v in r) for r in st[1:] if r[4] >= 5]
    small = lambda p: max(p[2], p[3]) <= size * h
    rows = a.sum(1).astype(float)
    base = int(np.argmax(np.convolve(rows, np.ones(3), "same")))  # the joining stroke of the script
    # Letters of this line only: not the tails of the line above or below, and not a ruled page border.
    big = [p for p in parts if not small(p) and p[1] <= base + .1 * h and p[1] + p[3] >= base - .15 * h
           and not (p[3] >= .93 * h and p[2] <= .15 * h)]
    if not big:
        return False
    left = min(p[0] for p in big)
    return any(small(p) and p[0] + p[2] <= left + 2 and p[4] >= fill * p[2] * p[3] and .45 < p[2] / p[3] < 2.2
               and base - up * h <= p[1] + p[3] / 2 <= base + down * h for p in parts)


def clean(book: str) -> tuple[int, int]:
    f = LIB / book / "raw.json"
    raw, cut, kept = json.loads(f.read_text()), 0, 0
    for p in raw["pages"]:
        gray = np.asarray(Image.open(LIB / book / p["img"]).convert("L"))
        for l in p["lines"]:
            t = l["words"][-1][0]
            if l["role"] == "pagenum" or not re.search(r"(?<![.…])\.$", t):
                continue
            if has_stop(gray, l["box"]):
                kept += 1
                continue
            cut += 1
            if t == ".":
                l["words"].pop()
            else:
                l["words"][-1][0] = t[:-1]
            l.pop("lx", None)
        p["lines"] = [l for l in p["lines"] if l["words"]]
    f.write_text(json.dumps(raw, ensure_ascii=False, separators=(",", ":")))
    return cut, kept


if __name__ == "__main__":
    for b in ids(sys.argv[1:]):
        print(b, "stops removed %d, kept %d" % clean(b), flush=True)
