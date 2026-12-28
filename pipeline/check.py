"""Are the proofreader's answers all there? Prints how many are whole, and the batches to run (again)."""
import json
import re

from job import PROOF, load

ok, missing, broken = 0, [], []
for k in load(PROOF / "index.json", {}):
    f = PROOF / k / "answer.json"
    if not f.exists():
        missing.append(k)
        continue
    try:
        a = {re.sub(r"\D", "", p).lstrip("0") for p in json.loads(f.read_text(encoding="utf-8"))}
    except ValueError:
        broken.append(k)
        continue
    pages = set(re.findall(r"^=== page (\d+)", (PROOF / k / "ocr.txt").read_text(encoding="utf-8"), re.M))
    if pages <= a:
        ok += 1
    else:
        broken.append(k)
print(ok, "whole; missing:", " ".join(missing) or "none", "; broken:", " ".join(broken) or "none")
