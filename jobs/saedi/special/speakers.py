"""Saedi's plays print the speaker's name in a column of its own, right of the speech. Put each name on the line before
its speech. Run after stops, before batches. usage: speakers.py ID ..."""
import json
import re
import statistics as st
import sys
from collections import Counter
from pathlib import Path

LIB = Path(__file__).resolve().parents[1] / "library"
mid = lambda l: (l["box"][1] + l["box"][3]) / 2
text = lambda l: " ".join(w[0] for w in l["words"])
clean = lambda t: re.sub(r"[\s.:]+$", "", t.replace("‌", " ")).strip()

for book in sys.argv[1:]:
    f = LIB / book / "raw.json"
    raw = json.loads(f.read_text())
    if raw.get("speakers"):
        sys.exit(f"{book}: done already")
    pages = [(p, [l for l in p["lines"] if l["role"] not in ("pagenum", "header", "figure_text")]) for p in raw["pages"]]
    edge = {}  # where the speech ends and the names begin: the rightmost edge three lines share, names aside
    for p, L in pages:
        rights = sorted((l["box"][2] for l in L if len(l["words"]) >= 4), reverse=True)
        top = max((l["box"][2] for l in L), default=0)
        for r in rights:
            same = [x for x in rights if r - 40 <= x <= r]
            if len(same) >= 3 and top - st.median(same) > 70:
                edge[p["n"]] = st.median(same)
                break
    gap = st.median(max(l["box"][2] for l in L) - edge[p["n"]] for p, L in pages if p["n"] in edge)
    if gap < 90:
        sys.exit(f"{book}: no column of names (gap {gap})")
    known = Counter(clean(text(l)) for p, L in pages if p["n"] in edge for l in L if l["box"][0] > edge[p["n"]])
    names = {t for t, k in known.items() if k >= 3}
    first = {t.split()[0] for t in names}
    placed = odd = split = 0
    odd_lines = []
    for p, L in pages:
        if not L:
            continue
        hits = [l["box"][2] for l in L if clean(text(l)) in names]
        e = edge.get(p["n"]) or (max(hits) - gap if hits else None)
        if e is None:
            continue
        many = sum(l["box"][2] > e + gap * .6 for l in L) >= 4  # a page of dialogue: whatever stands out there is a name
        h = st.median(l["box"][3] - l["box"][1] for l in L)
        speech, tags = [], []
        for l in p["lines"]:
            if l in L and l["box"][0] > e - 12 and len(l["words"]) <= 5:
                l["words"][-1][0] = re.sub(r"[\s.:]+$", "", l["words"][-1][0])
                l["words"] = [w for w in l["words"] if w[0]]
                if l["words"]:
                    l.update(role="body", conf=1.0, speaker=True)
                    tags.append(l)
                    placed += 1
                    odd += clean(text(l)) not in names
                continue
            if l in L and l["box"][2] > e + gap * .6:  # the name and its speech read as one line
                k = next((i for i, w in enumerate(l["words"]) if w[1] < e - 12), len(l["words"]))
                own = l["words"][:k]
                if own and k < len(l["words"]) and (many or len(hits) >= 3 or clean(own[0][0]).rstrip("*") in first) or own and clean(" ".join(w[0] for w in own)) in names:
                    own[-1][0] = re.sub(r"[\s.:]+$", "", own[-1][0])
                    x0, y0, x1, y1 = l["box"]
                    t = dict(box=[int(min(w[1] for w in own)), y0, x1, y1], words=own, role="body", conf=1.0, speaker=True)
                    l["words"] = l["words"][k:]
                    l["box"] = [x0, y0, int(e), y1]
                    l.pop("lx", None)
                    tags.append(t)
                    placed += 1
                    split += 1
                else:
                    odd_lines.append((p["n"], text(l)[:40]))
            speech.append(l)
        speech.sort(key=mid)
        for t in sorted(tags, key=mid, reverse=True):  # before the speech printed level with it
            near = [i for i, l in enumerate(speech) if not l.get("speaker") and abs(mid(l) - mid(t)) < .65 * h]
            k = min(near, key=lambda i: abs(mid(speech[i]) - mid(t))) if near else next(
                (i for i, l in enumerate(speech) if mid(l) > mid(t)), len(speech))
            speech.insert(k, t)
        p["lines"] = speech
    raw["speakers"] = placed
    f.write_text(json.dumps(raw, ensure_ascii=False, separators=(",", ":")))
    print(f"{book}: {placed} names placed ({odd} rare), {split} cut from their speech, {len(odd_lines)} left joined: {odd_lines[:12]}")
