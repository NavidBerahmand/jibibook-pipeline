"""Score Ketab readers on the hand-checked benchmark lines (bench/human/sNN.tsv), on letters as reader/score.py does.

Columns: page  = Ketab's reading in the library (page-level, from raw.json)
         MODEL = a reader model run on the line crops (default: the released v8)
usage: HF_HOME=../.hf-ketab ../.venv-ketab/bin/python score_bench.py [model.onnx ...] [--show N]
"""
import sys, unicodedata
from collections import defaultdict
from pathlib import Path

B = Path(__file__).resolve().parent / "bench"
LETTERS = str.maketrans({"ك": "ک", "ي": "ی", "ى": "ی", "ئ": "ی", "ة": "ه", "ۀ": "ه", "أ": "ا", "إ": "ا", "ٱ": "ا", "ؤ": "و",
                         **{chr(0x06F0 + i): str(i) for i in range(10)}, **{chr(0x0660 + i): str(i) for i in range(10)}})
PUNCT = set('"«»“”،,؛;؟?:.!-–—_*()[]/…')


def letters(t: str) -> str:
    t = "".join(c for c in unicodedata.normalize("NFC", t) if unicodedata.category(c) != "Mn")
    return "".join(c for c in t.replace("ـ", "").translate(LETTERS) if not c.isspace() and c != "‌" and c not in PUNCT)


def lev(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def load():
    rows = [l.split("\t") for l in (B / "ketab.tsv").read_text().splitlines()]
    gold = {}
    for f in sorted((B / "human").glob("s*.tsv")):
        s = int(f.stem[1:])
        for l in f.read_text().splitlines():
            k, text, *_ = l.split("\t") + [""]
            row = (s - 1) * 10 + int(k) - 1
            # moayyer-ol-mamalek (1390) is not letterpress; a line with an unreadable stretch has no full gold
            if text and text != "SKIP" and "؟" not in text and not rows[row][0].startswith("moayyer-ol-mamalek"):
                gold[row] = text
    return rows, gold


def default_model() -> str:
    from huggingface_hub import hf_hub_download
    from ketab_ocr.ocr import DEFAULT_VERSION, HUB_REPO
    return hf_hub_download(HUB_REPO, f"models/{DEFAULT_VERSION}.onnx")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    show = int(sys.argv[sys.argv.index("--show") + 1]) if "--show" in sys.argv else 0
    args = [a for a in args if not a.isdigit()]
    rows, gold = load()
    idx = sorted(gold)
    systems = {"page": [rows[i][2] for i in idx]}
    from ketab_ocr import KetabOCR
    for m in args or [default_model()]:
        systems[Path(m).stem] = KetabOCR(m).read_many([B / "lines" / f"{rows[i][0]}.png" for i in idx])
    tot = defaultdict(lambda: [0, 0])
    for name, hyps in systems.items():
        for i, h in zip(idx, hyps):
            g = letters(gold[i])
            d = lev(g, letters(h))
            for key in (rows[i][1], rows[i][0].rsplit("-p", 1)[0]):
                tot[(name, key)][0] += d
                tot[(name, key)][1] += len(g)
    keys = ["damaged", "clean"] + sorted({rows[i][0].rsplit("-p", 1)[0] for i in idx})
    print(f"{'set':22}{'lines':>6}" + "".join(f"{n[:12]:>13}" for n in systems))
    for k in keys:
        n = sum(1 for i in idx if k in (rows[i][1], rows[i][0].rsplit("-p", 1)[0]))
        print(f"{k:22}{n:6}" + "".join(f"{(1 - tot[(s, k)][0] / max(1, tot[(s, k)][1])) * 100:13.2f}" for s in systems))
    if show:
        name = list(systems)[-1]
        worst = sorted(zip(idx, systems[name]), key=lambda x: -lev(letters(gold[x[0]]), letters(x[1])))[:show]
        for i, h in worst:
            print(f"\n{rows[i][0]}\n  gold: {gold[i]}\n  {name}: {h}")


if __name__ == "__main__":
    main()
