"""Cut lines of the cleaner scan (alt/<id>) for hand transcription: Ketab and Bina both read this typeface poorly
even when clean (about 88% of letters), so its labels have to come from a person; the clean image makes that
easier and more certain, and each label later serves the clean crop and its damaged twin. Pages that could match a
benchmark page are left out. Writes data/<id>-clean/{lines,sheets}/ and names.tsv.
usage: ../.venv-coreml/bin/python cut_alt.py ID N
"""
import json, random, sys
from pathlib import Path
from PIL import Image, ImageDraw

from make_agreed import AR

HERE = Path(__file__).resolve().parent
book, n = sys.argv[1], int(sys.argv[2])
alt = json.loads((HERE / "alt" / book / "raw.json").read_text())["pages"]
held = {int(l.split("\t")[0].rsplit("-p", 1)[1][:3]) for l in (HERE / "bench" / "ketab.tsv").read_text().splitlines()
        if l.startswith(book + "-p")}
near = {h + d for h in held for d in range(0, 9)}  # the clean scan runs 3-5 pages ahead
out = HERE / "data" / f"{book}-clean"
(out / "lines").mkdir(parents=True, exist_ok=True)
(out / "sheets").mkdir(exist_ok=True)
pool = []
for q in alt:
    if q["n"] in near:
        continue
    tops = sorted(l["box"][1] for l in q["lines"])
    gaps = sorted(b - a for a, b in zip(tops, tops[1:]) if b > a)
    pitch = gaps[len(gaps) // 2] if len(gaps) >= 3 else 1e9
    for j, l in enumerate(q["lines"]):
        if len(AR.findall(l["ketab"])) >= 15 and l["box"][3] - l["box"][1] <= 1.1 * pitch:
            pool.append((q, j, l["box"]))
names = []
for q, j, (x0, y0, x1, y1) in sorted(random.Random(17).sample(pool, n), key=lambda t: (t[0]["n"], t[1])):
    im = Image.open(HERE / "alt" / book / q["img"]).convert("L")
    pad = max(3, (y1 - y0) // 4)
    name = f"alt-p{q['n']:03d}-l{j:02d}"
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
