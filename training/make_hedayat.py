"""Training lines from the Hedayat books Opus proofread against the scan (method proof, not edit): the label is
Ketab's own reading, print spacing kept, with only the letters Opus corrected put in. Unlike data/agreed, these
include the lines Ketab gets wrong. Lines it got wrong are listed HARD times. «بوف کور» stays out: it is the test.
Writes data/hedayat/labels.tsv, data/boof/labels.tsv (label = ft3's reading, only for naming) and mix4/labels.tsv.
usage: ../.venv/bin/python make_hedayat.py"""
import difflib
import json
import random
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "reader"))
from make_lines_util import single  # noqa: E402
from persian import letters, persian  # noqa: E402
import unicodedata  # noqa: E402

LIB, PROOF = HERE.parent / "reader" / "library", HERE.parent / "reader" / "archive" / "proof"
BOOKS = "al-besat gorouh-e-mahkumin karnameh-ardeshir maziar sag-e-velgard se-ghatre-khun zende-be-gur".split()
HARD, OLD = 4, 14000
isl = lambda c: unicodedata.category(c)[0] in "LMN"


def patched(raw, good):
    """raw with its letters made those of good; None when they are too far apart to trust the pairing"""
    a, b = letters(raw), letters(good)
    if a == b:
        return raw, 0
    if difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() < .85:
        return None, 0
    pos = [i for i, c in enumerate(raw) if isl(c)]
    if len(pos) != len(a):
        return None, 0
    out, n = list(raw), 0
    for op, i, j, k, m in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        n += 1
        if i == j:
            if i < len(pos): out[pos[i]] = b[k:m] + out[pos[i]]
            else: out[pos[-1]] += b[k:m]
        else:
            out[pos[i]] = b[k:m]
            for q in range(i + 1, j): out[pos[q]] = ""
    return "".join(out), n


def crop(im, box, path):
    x0, y0, x1, y1 = box
    pad = max(3, (y1 - y0) // 4)
    im.crop((max(0, x0 - pad), max(0, y0 - pad), min(im.width, x1 + pad), min(im.height, y1 + pad))).save(path)


def main():
    rows, hard = [], 0
    for b in BOOKS + ["boof-e-kour"]:
        raw = json.loads((LIB / b / "raw.json").read_text()); ans = json.loads((PROOF / f"{b}.json").read_text())["pages"]
        kept = fixed = 0; test = []
        for p in raw["pages"]:
            a = (ans.get(str(p["n"])) or {}).get("answer")
            if not a:
                continue
            ed = {c["i"]: c["text"] for c in a["lines"]}; im = None
            for i, l in enumerate(p["lines"]):
                t = persian(" ".join(w[0] for w in l["words"]))
                if l.get("role") in ("header", "pagenum", "other", "figure_text") or i in a["drop"] or not t.strip():
                    continue
                if im is None: im = Image.open(LIB / b / p["img"]).convert("L")
                name = f"{b}-p{p['n']:03d}-l{i:02d}.png"
                if b == "boof-e-kour":
                    crop(im, l["box"], HERE / "data" / "boof" / name); test.append(f"{name}\t{t}"); continue
                if not single(l, p) or len(letters(t)) < 8:
                    continue
                g, n = patched(t, persian(ed.get(i, t)))
                if g is None:
                    continue
                crop(im, l["box"], HERE / "data" / "hedayat" / name)
                rows += [f"../data/hedayat/{name}\t{g}"] * (HARD if n else 1); kept += 1; fixed += n > 0
        if test: (HERE / "data" / "boof" / "labels.tsv").write_text("\n".join(test) + "\n")
        print(b, kept, "lines,", fixed, "of them corrected", len(test) or "", flush=True)
    old = [f"../data/{l}" for l in (HERE / "data" / "labels.tsv").read_text().splitlines() if l.strip()]
    random.seed(4); rows += random.sample(old, OLD); random.shuffle(rows)
    (HERE / "mix4" / "labels.tsv").write_text("\n".join(rows) + "\n"); print(len(rows), "rows")


main()
