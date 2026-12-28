"""Cut the books into folders of five pages for the proofreader: proof/<NNN>/ with ocr.txt and one image per page.

Also writes proof/HOWTO.md (PROOFREAD.md with the author's name in it) and proof/index.json, which says what each folder
holds. The answers name lines by their number in raw.json, so do not run read.py, stops.py or a script in special/
again once the proofreading has begun.
usage: batches.py [ID ...]      new books go in folders after the ones already there
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from edits import pages_of
from job import AUTHOR, BOOKS, LIB, PROOF, ids, load
from persian import persian

SKIP_ROLES = {"header", "pagenum", "other", "figure_text"}  # running heads, folios, ornaments: tidy.py drops them
SIZE = 5


def text_of(line: dict) -> str:
    return " ".join(w[0] for w in line["words"])


def frame(im, L) -> tuple[int, int, int, int]:
    """What the proofreader sees of a page: every line the OCR found, and print it missed around them, such as the
    bent first line of a photographed page, or the end of a line that runs past its box."""
    x0, y0 = max(0, min(l["box"][0] for l in L) - 45), max(0, min(l["box"][1] for l in L) - 30)
    x1, y1 = min(im.width, max(l["box"][2] for l in L) + 30), min(im.height, max(l["box"][3] for l in L) + 25)
    high = sorted(l["box"][3] - l["box"][1] for l in L)[len(L) // 2]
    _, _, st, _ = cv2.connectedComponentsWithStats((np.asarray(im) < 130).astype("uint8"))
    st = st[1:]
    st = st[(st[:, 4] > 40) & (st[:, 3] < high * 1.5) & (st[:, 3] > 6) & (st[:, 2] < high * 5)]  # no dust, no table's edge
    while True:
        out = (st[:, 1] < y0) | (st[:, 1] + st[:, 3] > y1) | (st[:, 0] < x0) | (st[:, 0] + st[:, 2] > x1)
        near = ((st[:, 1] + st[:, 3] > y0 - high) & (st[:, 1] < y1 + high)
                & (st[:, 0] + st[:, 2] > x0 - high / 2) & (st[:, 0] < x1 + high / 2))
        g = st[out & near]
        if len(g) < 3:
            return tuple(map(int, (x0, y0, x1, y1)))
        x0, y0 = max(0, min(x0, g[:, 0].min() - 20)), max(0, min(y0, g[:, 1].min() - 20))
        x1 = min(im.width, max(x1, (g[:, 0] + g[:, 2]).max() + 20))
        y1 = min(im.height, max(y1, (g[:, 1] + g[:, 3]).max() + 20))
        if (x0, y0, x1, y1) == (0, 0, im.width, im.height):
            return x0, y0, x1, y1


def cut(job) -> None:
    book, p, d = job
    im = Image.open(LIB / book / p["img"]).convert("L")
    im = im.crop(frame(im, [l for l in p["lines"] if l["role"] != "pagenum"]))
    k = min(1.4, 1960 / im.height, 1960 / im.width)
    im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS).save(d / f"p{p['n']:03d}.png")


def main() -> None:
    PROOF.mkdir(exist_ok=True)
    index, jobs = load(PROOF / "index.json", {}), []
    done = {book for book, _ in index.values()}
    b = max(map(int, index), default=0)
    for book in ids(sys.argv[1:]):
        if book in done:
            print(book, "is in proof/ already")
            continue
        raw = json.loads((LIB / book / "raw.json").read_text(encoding="utf-8"))
        out = pages_of(BOOKS[book].get("skip", []))  # covers, imprints, the publisher's lists: front.json drops them too
        P = [p for p in raw["pages"] if p["n"] not in out and any(l["role"] not in SKIP_ROLES for l in p["lines"])]
        for k in range(0, len(P), SIZE):
            b += 1
            d, chunk = PROOF / f"{b:03d}", P[k:k + SIZE]
            d.mkdir(exist_ok=True)
            index[d.name] = [book, [p["n"] for p in chunk]]
            (d / "ocr.txt").write_text(f"{raw['title']}\n\n" + "\n\n".join(f"=== page {p['n']}\n" + "\n".join(
                f"[{i}] {persian(text_of(l))}" for i, l in enumerate(p["lines"]) if l["role"] not in SKIP_ROLES)
                for p in chunk) + "\n", encoding="utf-8")
            jobs += [(book, p, d) for p in chunk]
    with ProcessPoolExecutor(8) as pool:
        list(pool.map(cut, jobs, chunksize=8))
    howto = (Path(__file__).parent / "PROOFREAD.md").read_text(encoding="utf-8")
    (PROOF / "HOWTO.md").write_text(howto.replace("{author}", AUTHOR), encoding="utf-8")
    (PROOF / "index.json").write_text(json.dumps(index), encoding="utf-8")
    print(len(index), "batches,", len(jobs), "new pages")


if __name__ == "__main__":
    main()
