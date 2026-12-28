"""The proofreader's letter changes worth a look on the scan: a common word gone, or a word never seen before put in.
Reads proof/changes.tsv (apply.py). Lines it added or dropped are listed with a star."""
import difflib

from job import PROOF
from words import corpus, plain

C = corpus()
n = 0
for r in (PROOF / "changes.tsv").read_text(encoding="utf-8").splitlines():
    b, p, i, old, new = r.split("\t")
    if old == "+" or new == "-":
        print("*", b, p, i, old, "→", new)
        continue
    a, c = plain(old), plain(new)
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, c, autojunk=False).get_opcodes():
        if op == "equal" or "".join(a[i1:i2]) == "".join(c[j1:j2]):
            continue
        o, w = a[i1:i2], c[j1:j2]
        if (o and all(C[x] >= 2 for x in o)) or any(C[x] < 1 for x in w):
            print(b, p, i, " ".join(o), "→", " ".join(w), "|", new)
            n += 1
print(n)
