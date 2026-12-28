"""Places where two printed lines stand further apart than the page's own spacing: a break between sections (put "***"
there in fixes.json) or a line the OCR never saw. Also ink below the last line, where a skipped line hides best.
Lines the proofreader added count as found.
usage: JOB=... gaps.py [ID ...]"""
import statistics
import sys

import numpy as np
from PIL import Image

from job import ANSWERS, BOOKS, LIB, ids, load

for b in ids(sys.argv[1:]):
    answers = load(ANSWERS / f"{b}.json", {}).get("pages", {})
    skip = {n for s in BOOKS[b].get("skip", []) for a, _, z in [str(s).partition("-")] for n in range(int(a), int(z or a) + 1)}
    print("##", b)
    for p in load(LIB / b / "raw.json", {}).get("pages", []):
        body = [(i, l) for i, l in enumerate(p["lines"]) if l["role"] not in ("header", "footer", "pagenum") and len("".join(w[0] for w in l["words"])) > 2]
        if p["n"] in skip or len(body) < 8:
            continue
        mid = [(l["box"][1] + l["box"][3]) / 2 for _, l in body]
        step = statistics.median(b2 - a for a, b2 in zip(mid, mid[1:]))
        if step <= 0:
            continue
        found = {m["after"] for m in answers.get(str(p["n"]), {}).get("answer", {}).get("missing", [])}
        for (i, _), (j, l), a, z in zip(body, body[1:], mid, mid[1:]):
            if z - a > 1.6 * step and not found & set(range(i, j)):
                print(f"{p['n']}:{i}", f"{(z - a) / step:.1f} lines", "|", " ".join(w[0] for w in l["words"])[:50])
        im = Image.open(LIB / b / "pages" / p["img"].split("/")[-1]).convert("L")
        k = im.width / p["w"]
        x0, x1 = min(l["box"][0] for _, l in body), max(l["box"][2] for _, l in body)
        low = max(l["box"][3] for l in p["lines"] if l["words"])
        # A whole line of ink: dark in many places across the text's width, not a speck or the edge of the sheet.
        strip = np.asarray(im)[int((low + .3 * step) * k):int((low + 1.4 * step) * k), int(x0 * k):int(x1 * k)] < 110
        if strip.size and max(found, default=-1) < body[-1][0] and strip.any(axis=0).mean() > .35 and strip.mean() < .35:
            print(f"{p['n']}:{body[-1][0]}", "ink under the last line")
