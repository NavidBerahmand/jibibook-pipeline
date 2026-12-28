"""Titles the proofreader could not reach, since the site keeps them apart from the lines: seen on the scans.
Run once, after recheck.py apply --write:  JOB=hedayat python3 jobs/hedayat/special/titles.py"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "pipeline"))
from job import SITE  # noqa: E402

TITLES = {"vagh-vagh-sahab": {"قضیه ساقیا": "قضیه ساق پا"}, "parvin": {"پردهٔ یکم": "پردهٔ نخست"}}
HEADS = {"chand-dastan": [(23, "دهنم خشک شده.", "۲ـ غلام")]}  # page, the line it stands over, the heading

for b in {*TITLES, *HEADS}:
    f = SITE / f"library/{b}/text.json"
    book = json.loads(f.read_text(encoding="utf-8"))
    for p in book["pages"]:
        for l in p["lines"]:
            if isinstance(l, list) and len(l) > 2 and l[2].get("ch") in TITLES.get(b, {}):
                l[2]["ch"] = TITLES[b][l[2]["ch"]]
                print(b, l[2]["ch"])
        for n, over, head in HEADS.get(b, []):
            at = [i for i, l in enumerate(p["lines"]) if (l if isinstance(l, str) else l[0]).startswith(over)]
            if p["n"] == n and at and [head, "h"] not in p["lines"]:
                p["lines"].insert(at[0], [head, "h"])
                print(b, head)
    f.write_text(json.dumps(book, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
