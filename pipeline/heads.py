"""Lines the OCR took for running heads that are really text: a speaker's name, a short first line, «پایان».

The proofreader never sees a line with that role (batches.py leaves them out), so nothing else catches these. Run it after
tidy.py, look at the odd ones on the scan, and put the rest back with --write, which adds them to fixes.json; then run
apply.py --write and tidy.py again.

usage: heads.py [ID ...]            list them: page:line | the line above | «the line» | the line below
       heads.py --write [ID ...]    also add them to fixes.json (a line already there is left as it is)
"""
import collections
import difflib
import json
import re
import sys

import tidy
from batches import SKIP_ROLES
from job import BOOKS, JOB, LIB, ids, load
from persian import persian

LETTERS = lambda s: re.sub(r"[\W\d_]", "", persian(s).replace("آ", "ا"))
LIKE = lambda a, b: difflib.SequenceMatcher(None, a, b).ratio() >= .6


def suspects(b: str, front: dict):
    raw = json.loads((LIB / b / "raw.json").read_text(encoding="utf-8"))
    shown = {p["n"] for p in json.loads((LIB / b / "book.json").read_text(encoding="utf-8"))["pages"]}
    for p in raw["pages"]:
        for i, l in enumerate(p["lines"]):
            l["i"] = i
    tidy.proofread(raw)
    names = {LETTERS(n) for n in front.get("solo", [])}
    pages = [p for p in raw["pages"] if p["n"] in shown]
    dropped = [(p, l, LETTERS(tidy.text_of(l))) for p in pages for l in p["lines"] if l["role"] in ("header", "figure_text")]
    often = collections.Counter(k for _, _, k in dropped)
    heads = {k for k, c in often.items() if c >= 3 and k not in names}
    heads |= {LETTERS(t) for t in (BOOKS[b]["title"], *(c.get("title", "") for c in front.get("chapters", [])))} - names - {""}
    for p, l, k in dropped:
        if len(k) < 2 or k not in names and any(LIKE(k, h) for h in heads):
            continue
        body = [m for m in p["lines"] if m["role"] not in SKIP_ROLES | {"proof_drop"}]
        above = [m for m in body if p["lines"].index(m) < p["lines"].index(l)]
        around = [tidy.text_of(m) for m in (above[-1:] or [None]) + body[len(above):][:1] if m]
        row = [m for m in body if abs(sum(m["box"][1::2]) - sum(l["box"][1::2])) < l["box"][3] - l["box"][1]]
        if any(LETTERS(t) == k for t in around + [tidy.text_of(m) for m in above[-2:-1]]) or k in names and any(LETTERS(tidy.text_of(m)).startswith(k) for m in row):
            continue  # the proofreader missed it on the page and gave it back
        yield p["n"], l["i"], around[0] if above else "", tidy.text_of(l), around[-1] if len(body) > len(above) else ""


def main() -> None:
    write = "--write" in sys.argv
    path = JOB / "fixes.json"
    fixes, front = load(path, {}), load(JOB / "front.json", {})
    for b in ids([a for a in sys.argv[1:] if a != "--write"]):
        found = list(suspects(b, front.get(b, {})))
        print("##", b, len(found))
        for n, i, up, t, down in found:
            print(f"{n}:{i} | {up[-38:]} | «{t}» | {down[:42]}")
            if write:
                fixes.setdefault(b, {}).setdefault(str(n), {}).setdefault(str(i), t)
    if write:
        rows = (f" {json.dumps(b)}: {json.dumps(v, ensure_ascii=False)}" for b, v in fixes.items())
        path.write_text("{\n" + ",\n".join(rows) + "\n}\n", encoding="utf-8")


if __name__ == "__main__":
    main()
