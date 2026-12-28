"""Cut single body lines of one book for hand transcription as training data, never from benchmark pages.
Writes data/<book>/lines/*.png, data/<book>/names.tsv and numbered sheets data/<book>/sheets/sNN.png (10 lines each).
usage: ../.venv-coreml/bin/python cut_extra.py BOOK N
"""
import json, random, sys
from pathlib import Path
from PIL import Image, ImageDraw

from make_agreed import AR, LIB, single

HERE = Path(__file__).resolve().parent
book, n = sys.argv[1], int(sys.argv[2])
out = HERE / "data" / book
(out / "lines").mkdir(parents=True, exist_ok=True)
(out / "sheets").mkdir(exist_ok=True)
held = {l.split("\t")[0].rsplit("-l", 1)[0] for l in (HERE / "bench" / "ketab.tsv").read_text().splitlines()}
raw = json.loads((LIB / book / "raw.json").read_text())
pool = []
for pg in raw["pages"]:
    if f"{book}-p{pg['n']:03d}" in held:
        continue
    for i, l in enumerate(pg["lines"]):
        text = " ".join(w[0] for w in l.get("words", []))
        if l.get("role") == "body" and len(AR.findall(text)) >= 15 and single(l, pg):
            pool.append((pg["n"], i, l["box"]))
names = []
for pn, i, (x0, y0, x1, y1) in sorted(random.Random(13).sample(pool, n)):
    im = Image.open(LIB / book / "pages" / f"p{pn:03d}.webp").convert("L")
    pad = max(3, (y1 - y0) // 4)
    name = f"{book}-p{pn:03d}-l{i:02d}"
    im.crop((max(0, x0 - pad), max(0, y0 - pad), min(im.width, x1 + pad), min(im.height, y1 + pad))).save(out / "lines" / f"{name}.png")
    names.append(name)
(out / "names.tsv").write_text("".join(f"{k}\t{nm}\n" for k, nm in enumerate(names, 1)))
for s in range(0, len(names), 10):
    ims = [Image.open(out / "lines" / f"{nm}.png") for nm in names[s:s + 10]]
    ims = [im.resize((round(im.width * 64 / im.height), 64), Image.LANCZOS) for im in ims]
    W = max(im.width for im in ims) + 50
    sheet = Image.new("L", (W, sum(im.height + 16 for im in ims)), 255)
    d, y = ImageDraw.Draw(sheet), 0
    for k, im in enumerate(ims, 1):
        d.text((4, y + im.height // 2 - 5), str(k), fill=0)
        sheet.paste(im, (W - im.width, y))
        d.line((0, y + im.height + 8, W, y + im.height + 8), fill=170)
        y += im.height + 16
    sheet.save(out / "sheets" / f"s{s // 10 + 1:02d}.png")
print(len(pool), "candidate lines,", len(names), "cut")
