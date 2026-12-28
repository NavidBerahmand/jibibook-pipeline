"""A training set: data/labels.tsv (agreed + damaged lines) plus hand-transcribed lines of some books, each
repeated R times so a few hundred real lines of a rare typeface still weigh in. Writes mix/labels.tsv.
usage: python3 mix_human.py R BOOK [BOOK ...]
"""
import random, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
reps, books = int(sys.argv[1]), sys.argv[2:]
rows = [f"../data/{l}" for l in (HERE / "data" / "labels.tsv").read_text().splitlines() if l.strip()]
added = 0
for book in books:
    d = HERE / "data" / book
    if not (d / "names.tsv").exists():  # a ready labels.tsv (e.g. damaged twins)
        for l in (d / "labels.tsv").read_text().splitlines():
            if l.strip():
                rows += [f"../data/{book}/{l}"] * reps
                added += 1
        continue
    names = dict(l.split("\t") for l in (d / "names.tsv").read_text().splitlines())
    for f in sorted((d / "human").glob("s*.tsv")):
        s = int(f.stem[1:])
        for l in f.read_text().splitlines():
            k, text, *_ = l.split("\t") + [""]
            if text and text != "SKIP" and "؟" not in text:
                rows += [f"../data/{book}/lines/{names[str((s - 1) * 10 + int(k))]}.png\t{text}"] * reps
                added += 1
random.Random(3).shuffle(rows)
(HERE / "mix").mkdir(exist_ok=True)
(HERE / "mix" / "labels.tsv").write_text("\n".join(rows) + "\n")
print(added, "hand lines x", reps, "->", len(rows), "training lines")
