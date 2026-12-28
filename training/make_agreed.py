"""Training lines whose label two readers agree on: Ketab's reading of a body line in the library, kept only when
Bina, reading the same box, gives the same letters (spaces, ZWNJ, punctuation and diacritics ignored).

Letterpress books only (published up to 1357/2536, Persian, no manuscript facsimiles), and the four damaged
benchmark books minus their benchmark pages. Writes data/agreed/<book>-pNNN-lNN.png and data/agreed/labels.tsv
(finetune.py's format), plus data/agreed/stats.tsv.
usage: ../.venv-coreml/bin/python make_agreed.py [pages_per_book]
"""
import json, random, re, sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from microscopy import Microscopy  # noqa: E402
from score_bench import letters  # noqa: E402  (same letter normalisation as the benchmark)

LIB = HERE.parent / "reader" / "library"
OUT = HERE / "data" / "agreed"
LETTERPRESS = """afsanehaye-azarbayjan baba-goriot bahar-e-omr christine-o-kid dagh-e-nang dami-ba-khayyam dayi-jan-napoleon
donya-khane fetne gur-o-gahvare haft-maqale homa jadu kandokav kanduha-ye-shekaste ketab-e-ahmad khedmat-o-khiyanat
kheyme-shab-bazi macbeth mad-o-meh malakut maqalehaye-behrangi marqad-e-aqa masalek-ol-mohsenin panj-dastan
rah-e-rastegari shab-neshini shahr-e-sholugh shahriar shekar-e-saye siddhartha sigheh-avval sufigari tala-dar-mes
talash-e-maash tarikh-e-mozakkar tragedy-farang vahemeha ziba shiigari maziar mah-e-nakhshab
ayyam-e-mahbas se-maqale-digar tehran-e-makhuf seyr-hekmat""".split()
AR = re.compile(r"[ء-ی]")


def single(line, page) -> bool:
    """False when the line's box is taller than the page's line spacing allows, so its crop takes in the
    neighbouring lines too (skewed or tightly set pages): a one-line label on that would teach the wrong thing."""
    tops = sorted(l["box"][1] for l in page["lines"] if l.get("role") == "body")
    gaps = sorted(b - a for a, b in zip(tops, tops[1:]) if b > a)
    if len(gaps) < 3:
        return True
    return line["box"][3] - line["box"][1] <= 1.1 * gaps[len(gaps) // 2]


def main():
    per_book = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    held = {l.split("\t")[0].rsplit("-l", 1)[0] for l in (HERE / "bench" / "ketab.tsv").read_text().splitlines()}
    OUT.mkdir(parents=True, exist_ok=True)
    ocr, rnd = Microscopy(), random.Random(11)
    labels, stats = [], []
    for book in LETTERPRESS:
        raw = json.loads((LIB / book / "raw.json").read_text())
        pages = [p for p in raw["pages"] if f"{book}-p{p['n']:03d}" not in held]
        kept = tried = 0
        for pg in sorted(rnd.sample(pages, min(per_book, len(pages))), key=lambda p: p["n"]):
            body = [(i, l) for i, l in enumerate(pg["lines"]) if l.get("role") == "body"]
            body = [(i, l, " ".join(w[0] for w in sorted(l.get("words", []), key=lambda w: -w[2]))) for i, l in body]
            body = [b for b in body if len(AR.findall(b[2])) >= 10 and single(b[1], pg)]
            if not body:
                continue
            im = Image.open(LIB / book / "pages" / f"p{pg['n']:03d}.webp").convert("L")
            gray = np.asarray(im)
            reads = ocr.read(gray, [l["box"] for _, l, _ in body])
            for (i, l, text), (bina, _) in zip(body, reads):
                tried += 1
                if letters(text) != letters(bina):
                    continue
                x0, y0, x1, y1 = l["box"]
                pad = max(3, (y1 - y0) // 4)
                name = f"{book}-p{pg['n']:03d}-l{i:02d}.png"
                im.crop((max(0, x0 - pad), max(0, y0 - pad), min(im.width, x1 + pad), min(im.height, y1 + pad))).save(OUT / name)
                labels.append(f"{name}\t{text}")
                kept += 1
        stats.append(f"{book}\t{tried}\t{kept}")
        print(book, tried, kept, flush=True)
    (OUT / "labels.tsv").write_text("\n".join(labels) + "\n")
    (OUT / "stats.tsv").write_text("book\tlines\tagreed\n" + "\n".join(stats) + "\n")
    print(len(labels), "agreed lines")


if __name__ == "__main__":
    main()
