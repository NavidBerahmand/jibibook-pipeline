"""Page-level check: run Ketab's whole page pipeline (layout, line finding, reading) on library pages with a given
reader model, as the library build would, and score
  bench  each hand-checked benchmark line against the closest line the pipeline read on its page
  gold   reader/gold pages of other books (body text, layout pages left out): did anything get worse?
usage: HF_HOME=../.hf-ketab ../.venv-train/bin/python eval_pages.py MODEL.onnx [MODEL.onnx ...]
"""
import dataclasses, sys, tempfile
from collections import defaultdict
from pathlib import Path

from ketab_ocr import KetabOCR
from ketab_ocr.book import convert, load_models

from score_bench import letters, lev, load

HERE = Path(__file__).resolve().parent
LIB = HERE.parent / "reader" / "library"
GOLD = HERE.parent / "reader" / "gold"
LAYOUT = {"se-ghatre-khun-p008", "seyr-hekmat-p259", "gharbzadegi-p136"}
SKIP_ROLES = {"header", "pagenum"}


def read_pages(models, book, ns):
    imgs = [LIB / book / "pages" / f"p{n:03d}.webp" for n in ns]
    with tempfile.TemporaryDirectory() as tmp:
        res = convert(imgs, tmp, models=models, title=book)
    by = {p.name: p for p in res.pages}
    out = {}
    for n, img in zip(ns, imgs):
        page = by.get(img.stem) or next(p for k, p in by.items() if k.endswith(img.stem))
        out[n] = [l.text for l in page.in_order() if str(l.role) not in SKIP_ROLES]
    return out


def main():
    rows, gold = load()
    bench = defaultdict(set)
    for i in gold:
        b, n = rows[i][0].rsplit("-p", 1)
        bench[b].add(int(n[:3]))
    gpages = {}
    for f in sorted(GOLD.glob("*.txt")):
        if f.stem not in LAYOUT:
            b, n = f.stem.rsplit("-p", 1)
            gpages[(b, int(n))] = f.read_text().replace("---\n", "")
    need = defaultdict(set, {b: set(ns) for b, ns in bench.items()})
    for b, n in gpages:
        need[b].add(n)
    base = load_models()
    for m in sys.argv[1:]:
        models = dataclasses.replace(base, reader=KetabOCR(m))
        text = {b: read_pages(models, b, sorted(ns)) for b, ns in need.items()}
        tot = defaultdict(lambda: [0, 0])
        for i, g in gold.items():
            b, n = rows[i][0].rsplit("-p", 1)
            gl = letters(g)
            d = min((lev(gl, letters(t)) for t in text[b][int(n[:3])]), default=len(gl))
            for k in (rows[i][1], b):
                tot[("bench", k)][0] += d
                tot[("bench", k)][1] += len(gl)
        for (b, n), g in gpages.items():
            gl = letters(g)
            e = lev(gl, letters("".join(text[b][n])))
            for k in ("pages", b, f"{b}-p{n:03d}"):
                tot[("gold", k)][0] += e
                tot[("gold", k)][1] += len(gl)
        print(f"\n== {Path(m).stem}")
        for (kind, k), (e, n) in sorted(tot.items()):
            print(f"{kind:6}{k:22}{(1 - e / n) * 100:8.2f}  ({n} letters)")


if __name__ == "__main__":
    main()
