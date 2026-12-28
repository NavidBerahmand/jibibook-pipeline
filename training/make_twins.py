"""Give each hand-labelled line of the clean scan (data/<id>-clean) its damaged twin in the library scan: the body
line on the matching page (the clean scan runs 3-5 pages ahead) whose own reading is clearly closest to the label.
Writes data/<id>-twins/lines/*.png and labels.tsv.
usage: ../.venv-coreml/bin/python make_twins.py ID
"""
import json, sys
from pathlib import Path

from PIL import Image
from rapidfuzz.distance import Levenshtein

from make_agreed import LIB
from score_bench import letters

HERE = Path(__file__).resolve().parent
book = sys.argv[1]
src = HERE / "data" / f"{book}-clean"
out = HERE / "data" / f"{book}-twins"
(out / "lines").mkdir(parents=True, exist_ok=True)
bad = {p["n"]: p for p in json.loads((LIB / book / "raw.json").read_text())["pages"]}
names = dict(l.split("\t") for l in (src / "names.tsv").read_text().splitlines())
rows = []
for f in sorted((src / "human").glob("s*.tsv")):
    s = int(f.stem[1:])
    for l in f.read_text().splitlines():
        k, text, *_ = l.split("\t") + [""]
        if not text or text == "SKIP":
            continue
        m = int(names[str((s - 1) * 10 + int(k))].split("-p")[1][:3])
        g, cands = letters(text), []
        for n in range(m - 6, m - 1):
            for i, bl in enumerate(bad.get(n, {}).get("lines", [])):
                if bl.get("role") == "body":
                    t = " ".join(w[0] for w in bl.get("words", []))
                    cands.append((Levenshtein.normalized_similarity(g, letters(t)), n, i, bl["box"]))
        cands.sort(reverse=True)
        if not cands or cands[0][0] < .6 or (len(cands) > 1 and cands[1][0] > cands[0][0] - .2):
            continue
        _, n, i, (x0, y0, x1, y1) = cands[0]
        im = Image.open(LIB / book / bad[n]["img"]).convert("L")
        pad = max(3, (y1 - y0) // 4)
        name = f"{book}-p{n:03d}-l{i:02d}.png"
        im.crop((max(0, x0 - pad), max(0, y0 - pad), min(im.width, x1 + pad), min(im.height, y1 + pad))).save(out / "lines" / name)
        rows.append(f"lines/{name}\t{text}")
(out / "labels.tsv").write_text("\n".join(rows) + "\n")
print(len(rows), "twins")
