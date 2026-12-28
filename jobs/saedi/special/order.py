"""«عزاداران بیل»: the scan has printed pages 222 to 245 mixed in between 132 and 135, and lacks printed page 6, where
the first story opens. Puts the pages in their order and leaves number 5 free for the lost page.
Run once with JOB=saedi, after read.py and before stops.py."""
import json
import os

from job import LIB

d = LIB / "azadaran-e-bayal"
order = [*range(2, 130), 140, 151, *range(156, 243), *range(130, 140), *range(141, 151), *range(152, 156), 243]
assert sorted(order) == list(range(2, 244))
new = {old: i + (1 if i > 4 else 0) for i, old in enumerate(order, 2)}
if not (d / "order.json").exists():
    for f in ("raw-ocr.json", "raw.json"):
        raw = json.loads((d / f).read_text(encoding="utf-8"))
        by = {p["n"]: p for p in raw["pages"]}
        raw["pages"] = [{**by[o], "n": new[o], "img": f"pages/p{new[o]:03d}.webp"} for o in order]
        (d / f).write_text(json.dumps(raw, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.rename(d / "pages", d / "pages-as-scanned")
    (d / "pages").mkdir()
    for o in order:
        os.link(d / f"pages-as-scanned/p{o:03d}.webp", d / f"pages/p{new[o]:03d}.webp")
    (d / "order.json").write_text(json.dumps(new))
print("in order")
