"""Lay the benchmark lines out on numbered sheets (10 lines each, scaled to 64 px high) for transcription: bench/sheets/s01.png ...
Line k of sheet s is row (s-1)*10+k of bench/ketab.tsv."""
from pathlib import Path
from PIL import Image, ImageDraw

B = Path(__file__).resolve().parent / "bench"
names = [l.split("\t")[0] for l in (B / "ketab.tsv").read_text().splitlines()]
(B / "sheets").mkdir(exist_ok=True)
for s in range(0, len(names), 10):
    ims = [Image.open(B / "lines" / f"{n}.png") for n in names[s:s + 10]]
    ims = [im.resize((round(im.width * 64 / im.height), 64), Image.LANCZOS) for im in ims]
    W = max(im.width for im in ims) + 50
    sheet = Image.new("L", (W, sum(im.height + 16 for im in ims)), 255)
    d, y = ImageDraw.Draw(sheet), 0
    for k, im in enumerate(ims, 1):
        d.text((4, y + im.height // 2 - 5), str(k), fill=0)
        sheet.paste(im, (W - im.width, y))
        d.line((0, y + im.height + 8, W, y + im.height + 8), fill=170)
        y += im.height + 16
    sheet.save(B / "sheets" / f"s{s // 10 + 1:02d}.png")
print(len(names) // 10, "sheets")
