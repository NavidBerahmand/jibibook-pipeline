"""Words of the finished text seen in no other book and one letter-shape away from a common word: likely misreadings.
Look each one up on the scan (look.py); most are real, rare words.
usage: oov.py [ID ...]"""
import collections
import json
import sys

from job import LIB, ids
from words import corpus, plain

GROUPS = ("بپتثنی", "جچحخ", "دذ", "رزژ", "سش", "صض", "طظ", "عغ", "فق", "کگ")
SHAPE = str.maketrans({c: g[0] for g in GROUPS for c in g})

C, texts = corpus(), []
for b in ids([]):
    if (LIB / b / "book.json").exists():
        for p in json.loads((LIB / b / "book.json").read_text(encoding="utf-8"))["pages"]:
            texts += [(b, p["n"], " ".join(w[0] for w in l["words"])) for l in p["lines"]]
own = collections.Counter(w for _, _, t in texts for w in plain(t))
like = collections.defaultdict(collections.Counter)
for w, c in C.items():
    like[w.translate(SHAPE)][w] = c
wanted = ids(sys.argv[1:])
for b, n, t in texts:
    for w in plain(t) if b in wanted else []:
        if len(w) > 1 and C[w] == 0 and own[w] <= 1:
            best = like[w.translate(SHAPE)].most_common(1)
            if best and best[0][1] >= 3:
                print(b, n, w, "?", best[0][0], "|", t)
