"""Letter errors of reader models on the line crops of «بوف کور» (never in training) against ocr-llm-test/proof.
usage: HF_HOME=../.hf-ketab ../.venv-ketab/bin/python score_boof.py MODEL.onnx ..."""
import collections, difflib, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ocr-llm-test"))
from ketab_ocr import KetabOCR
from score_bench import letters
import re

def load(folder):
    return {int(d.name[1:]): re.sub(r"^---$", "", (d / "proof.txt").read_text(), flags=re.M) for d in Path(folder).glob("p[0-9][0-9][0-9]") if (d / "proof.txt").exists()}

ref = load(HERE.parent / "ocr-llm-test" / "proof")
D = HERE / "data" / "boof"
names = [l.split("\t") for l in (D / "labels.tsv").read_text().splitlines()]
names = [n for n in names if int(n[0].split("-p")[1][:3]) not in (2, 4, 6, 7)]
def score(name, hyps):
    pages = collections.defaultdict(str)
    for (f, _), h in zip(names, hyps): pages[int(f.split("-p")[1][:3])] += letters(h)
    kinds, tot = collections.Counter(), 0
    for n, t in pages.items():
        g = letters(ref[n]); tot += len(g)
        for op, i, j, a, b in difflib.SequenceMatcher(None, g, t, autojunk=False).get_opcodes():
            if op != "equal": kinds[f"{g[i:j]}>{t[a:b]}"] += 1
    print(f"{name}: {sum(kinds.values())} wrong places in {tot} letters; {kinds.most_common(12)}", flush=True)
score("library text", [n[1] for n in names])
for m in sys.argv[1:]:
    score(Path(m).stem, KetabOCR(m).read_many([D / n[0] for n in names]))
