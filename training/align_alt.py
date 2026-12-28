"""Carry labels from a cleaner scan of the same printing (alt/<id>/raw.json, see read_alt.py) to the damaged scan in
the library. A clean line counts only where Ketab and Bina read it the same; it labels the damaged line on the
matching page whose own (poor) reading is closest to it, when that match is clear. Benchmark pages, and the clean
pages that match them, are left out.

Writes data/<id>-alt/lines/*.png and labels.tsv: the damaged crops with the carried labels, and the clean crops
themselves made 1-bit like the library's scans.
usage: ../.venv-coreml/bin/python align_alt.py ID
"""
import json, sys
from collections import Counter
from pathlib import Path

from PIL import Image
from rapidfuzz.distance import Levenshtein

from make_agreed import AR, LIB, single
from score_bench import letters

HERE = Path(__file__).resolve().parent


def grams(texts, k=4):
    s = "".join(letters(t) for t in texts)
    return {s[i:i + k] for i in range(len(s) - k + 1)}


def main():
    book = sys.argv[1]
    alt = json.loads((HERE / "alt" / book / "raw.json").read_text())["pages"]
    bad = json.loads((LIB / book / "raw.json").read_text())["pages"]
    held = {int(l.split("\t")[0].rsplit("-p", 1)[1][:3]) for l in (HERE / "bench" / "ketab.tsv").read_text().splitlines()
            if l.startswith(book + "-p")}
    ag = [grams(l["ketab"] for l in p["lines"]) for p in alt]
    # page offset: the most common best match over pages with enough text
    votes = Counter()
    for p in bad:
        g = grams(" ".join(w[0] for w in l.get("words", [])) for l in p["lines"] if l.get("role") == "body")
        if len(g) > 200:
            best = max(range(len(alt)), key=lambda j: len(g & ag[j]) / (len(g | ag[j]) or 1))
            votes[best + 1 - p["n"]] += 1
    off = votes.most_common(1)[0][0]
    print("page offset", off, votes.most_common(3))
    out = HERE / "data" / f"{book}-alt"
    (out / "lines").mkdir(parents=True, exist_ok=True)
    rows, stats = [], Counter()
    for p in bad:
        if p["n"] in held or not (1 <= p["n"] + off <= len(alt)):
            continue
        q = alt[p["n"] + off - 1]
        clean = [l for l in q["lines"] if letters(l["ketab"]) == letters(l["bina"]) and len(AR.findall(l["ketab"])) >= 15]
        stats["clean agreed"] += len(clean)
        qim = Image.open(HERE / "alt" / book / q["img"]).convert("L")
        for j, l in enumerate(clean):
            x0, y0, x1, y1 = l["box"]
            pad = max(3, (y1 - y0) // 4)
            name = f"alt-p{q['n']:03d}-l{j:02d}.png"
            qim.crop((max(0, x0 - pad), max(0, y0 - pad), x1 + pad, y1 + pad)).point(lambda v: 0 if v < 140 else 255).save(out / "lines" / name)
            rows.append(f"lines/{name}\t{l['ketab']}")
        if not clean:
            continue
        pim = Image.open(LIB / book / p["img"]).convert("L")
        for i, l in enumerate(p["lines"]):
            text = " ".join(w[0] for w in sorted(l.get("words", []), key=lambda w: -w[2]))
            if l.get("role") != "body" or len(AR.findall(text)) < 15 or not single(l, p):
                continue
            stats["damaged lines"] += 1
            a = letters(text)
            sims = sorted(((Levenshtein.normalized_similarity(a, letters(c["ketab"])), k) for k, c in enumerate(clean)), reverse=True)
            if sims[0][0] < .6 or (len(sims) > 1 and sims[1][0] > sims[0][0] - .2):
                continue
            stats["damaged labelled"] += 1
            x0, y0, x1, y1 = l["box"]
            pad = max(3, (y1 - y0) // 4)
            name = f"bad-p{p['n']:03d}-l{i:02d}.png"
            pim.crop((max(0, x0 - pad), max(0, y0 - pad), min(pim.width, x1 + pad), min(pim.height, y1 + pad))).save(out / "lines" / name)
            rows.append(f"lines/{name}\t{clean[sims[0][1]]['ketab']}")
    (out / "labels.tsv").write_text("\n".join(rows) + "\n")
    print(dict(stats), len(rows), "rows")


if __name__ == "__main__":
    main()
