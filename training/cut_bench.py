"""Cut the benchmark: body lines from damaged letterpress books, plus clean letterpress lines as a control.

Writes bench/lines/<name>.png (the line as the reader's page scan has it) and bench/ketab.tsv (Ketab's reading).
usage: ../.venv-coreml/bin/python cut_bench.py
"""
import json, random, re
from pathlib import Path
from PIL import Image

LIB = Path(__file__).resolve().parent.parent / "reader" / "library"
OUT = Path(__file__).resolve().parent / "bench"
DAMAGED = {"ayyam-e-mahbas": 40, "se-maqale-digar": 40, "tehran-e-makhuf": 40, "seyr-hekmat": 40}
CLEAN = {"shiigari": 10, "maziar": 10, "mah-e-nakhshab": 10, "moayyer-ol-mamalek": 10}
AR = re.compile(r"[ء-ی]")
# seyr-hekmat is mostly clean: take its damaged lines only from the pages that read worst
SEYR_PAGES = [734, 733, 735, 736, 731, 732, 737, 738, 730, 739]


def lines_of(book, pages=None):
    r = json.loads((LIB / book / "raw.json").read_text())
    for pg in r["pages"]:
        if pages and pg["n"] not in pages:
            continue
        for i, l in enumerate(pg["lines"]):
            text = " ".join(w[0] for w in sorted(l.get("words", []), key=lambda w: -w[2]))
            if l.get("role") == "body" and len(AR.findall(text)) >= 15:
                yield pg["n"], i, l["box"], text


def main():
    (OUT / "lines").mkdir(parents=True, exist_ok=True)
    rows, rnd = [], random.Random(7)
    for group, books in (("damaged", DAMAGED), ("clean", CLEAN)):
        for book, k in books.items():
            pool = list(lines_of(book, SEYR_PAGES if book == "seyr-hekmat" else None))
            for n, i, (x0, y0, x1, y1), text in sorted(rnd.sample(pool, min(k, len(pool)))):
                im = Image.open(LIB / book / "pages" / f"p{n:03d}.webp").convert("L")
                pad = max(3, (y1 - y0) // 4)
                name = f"{book}-p{n:03d}-l{i:02d}"
                im.crop((max(0, x0 - pad), max(0, y0 - pad), min(im.width, x1 + pad), min(im.height, y1 + pad))).save(OUT / "lines" / f"{name}.png")
                rows.append(f"{name}\t{group}\t{text}")
    (OUT / "ketab.tsv").write_text("\n".join(rows) + "\n")
    print(len(rows), "lines")


main()
