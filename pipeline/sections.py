"""Section numbers inside a story («۲» alone in the middle of a page). They look like folios and stray marks, so a
number counts only where it carries on the count: one more than the last, or a new count from 1 (or from 2, when the
print leaves out the first). tidy.py keeps those centred; usage: sections.py [ID ...] lists them for a look."""
import json
import re
import sys

DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def value(line: dict) -> int | None:
    t = re.sub(r"[^\w]", "", "".join(w[0] for w in line["words"])).translate(DIGITS)
    return int(t) if re.fullmatch(r"[1-9]\d?", t) else None


def find(raw: dict) -> dict[tuple[int, int], int]:
    """{(page, id of the line): number}. Folios are known by keeping step with the page."""
    cand = []
    for p in raw["pages"]:
        L = p["lines"]
        for i, l in enumerate(L):
            v = value(l)
            if v is not None:
                cand.append((p["n"], i, v, l, p))
    near = lambda n, v, y: sum(1 for m, _, w, k, _ in cand  # at one height, page after page, and in step
                               if m != n and abs(m - n) <= 6 and m - w == n - v and abs(k["box"][1] - y) < 60)
    cand = [(n, l, v) for n, i, v, l, p in cand if near(n, v, l["box"][1]) < 5  # a folio keeps step with the pages
            and any(len(m["words"]) >= 3 and m["box"][1] > l["box"][1] for m in p["lines"])]  # or stands under the text
    # The best count through them: a step of one is worth most, a lost number in between less, a new count costs.
    best = []
    for k, (_, _, v) in enumerate(cand):
        score, back = (.2 if v == 1 else -.3 if v == 2 else -9), None
        for j in range(k):
            w = cand[j][2]
            step = 1 if v == w + 1 else .3 if w + 2 <= v <= w + 3 else -.1 if v == 1 else -.4 if v == 2 and w > 2 else None
            if step is not None and best[j][0] + step >= score:  # of equals the nearest, not a stray number pages back
                score, back = best[j][0] + step, j
        best.append((score, back))
    out, k = {}, max(range(len(best)), key=lambda k: best[k][0], default=None)
    if k is None or best[k][0] < 1:
        return {}
    while k is not None:
        out[(cand[k][0], id(cand[k][1]))] = cand[k][2]
        k = best[k][1]
    return dict(reversed(out.items()))


if __name__ == "__main__":
    from job import LIB, ids
    from tidy import proofread

    for b in ids(sys.argv[1:]):
        raw = json.loads((LIB / b / "raw.json").read_text(encoding="utf-8"))
        proofread(raw)
        got = [(n, v) for (n, _), v in find(raw).items()]
        print(b, " ".join(f"p{n}:{v}" for n, v in got))
        lost = [f"{w} (p{n}-{m})" for (n, v), (m, u) in zip(got, got[1:]) for w in range(v + 1 if u > v else 2, u) if u - v != 1]
        if lost:
            print("  not found:", ", ".join(lost))
