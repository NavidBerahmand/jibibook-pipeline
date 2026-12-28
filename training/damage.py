"""Synthetic print damage on 1-bit line crops, after what the damaged letterpress books show: broken and faded
strokes, lost dots, ink spread, coarse low-resolution scans, specks and show-through from the facing page.

Reads data/agreed (two readers agree on the label), writes data/damaged/<name>-dK.png, and data/labels.tsv for
finetune.py mixing both: every damaged copy plus a share of the clean lines, so the model keeps what it reads well.
usage: ../.venv-coreml/bin/python damage.py [copies=2] [clean_share=0.3]
"""
import random, sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
SRC, OUT = HERE / "data" / "agreed", HERE / "data" / "damaged"


def fade(ink, r):  # broken, faded strokes: knock out ink where a smooth noise field is low
    h, w = ink.shape
    s = r.choice([2, 3, 4])
    field = cv2.resize(np.random.default_rng(r.randrange(2**32)).random((h // s + 2, w // s + 2)).astype(np.float32),
                       (w, h), interpolation=cv2.INTER_CUBIC)
    return ink & (field > r.uniform(.1, .3)).astype(np.uint8)


def lose_dots(ink, r):  # small marks (dots, hamza, madda) vanish
    n, lab, st, _ = cv2.connectedComponentsWithStats(ink, 8)
    h = ink.shape[0]
    out = ink.copy()
    for i in range(1, n):
        # only dot-sized marks: short words like و or را are small components too and must not vanish
        if max(st[i, 2], st[i, 3]) <= .12 * h and r.random() < r.uniform(.15, .4):
            out[lab == i] = 0
    return out


def spread(ink, r):  # ink spread: strokes thicken and counters fill
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (r.choice([2, 3]), r.choice([2, 3])))
    return cv2.dilate(ink, k)


def thin(ink, r):
    return cv2.erode(ink, np.ones((2, 2), np.uint8)) if ink.shape[0] > 30 else ink


def coarse(ink, r):  # a low-resolution scan, binarised again
    h, w = ink.shape
    f = r.uniform(1.6, 2.6)
    small = cv2.resize(ink.astype(np.float32), (max(8, int(w / f)), max(8, int(h / f))), interpolation=cv2.INTER_AREA)
    small = (small > r.uniform(.35, .6)).astype(np.float32)
    return cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST).astype(np.uint8)


def specks(ink, r):
    h, w = ink.shape
    out = ink.copy()
    for _ in range(r.randint(3, 25)):
        y, x, s = r.randrange(h), r.randrange(w), r.choice([1, 1, 2, 3])
        out[y:y + s, x:x + s] = 1
    return out


def ghost(ink, r, other):  # show-through: the facing page's line, mirrored and broken up
    if other is None:
        return ink
    g = cv2.resize(other[:, ::-1], (ink.shape[1], ink.shape[0]), interpolation=cv2.INTER_NEAREST)
    keep = np.random.default_rng(r.randrange(2**32)).random(g.shape) < r.uniform(.1, .35)
    dy = r.randint(-ink.shape[0] // 3, ink.shape[0] // 3)
    return ink | (np.roll(g, dy, 0) & keep).astype(np.uint8)


OPS = [fade, lose_dots, spread, thin, coarse, specks]


def damage(ink, r, other=None):
    ops = r.sample(OPS, r.choice([1, 2, 2, 3]))
    if r.random() < .25:
        ink = ghost(ink, r, other)
    for op in ops:
        ink = op(ink, r)
    return ink


def main():
    copies = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    share = float(sys.argv[2]) if len(sys.argv) > 2 else .3
    OUT.mkdir(parents=True, exist_ok=True)
    r = random.Random(5)
    rows = [l.split("\t", 1) for l in (SRC / "labels.tsv").read_text().splitlines() if l.strip()]
    mix, prev = [], None
    for name, text in rows:
        gray = cv2.imread(str(SRC / name), cv2.IMREAD_GRAYSCALE)
        ink = (gray < 128).astype(np.uint8)
        for k in range(copies):
            out = damage(ink, r, prev)
            dn = f"{name[:-4]}-d{k}.png"
            cv2.imwrite(str(OUT / dn), ((1 - out) * 255).astype(np.uint8))
            mix.append(f"damaged/{dn}\t{text}")
        prev = ink
    n_clean = int(len(mix) * share / (1 - share))
    mix += [f"agreed/{n}\t{t}" for n, t in r.sample(rows, min(n_clean, len(rows)))]
    r.shuffle(mix)
    (HERE / "data" / "labels.tsv").write_text("\n".join(mix) + "\n")
    print(len(rows), "agreed lines ->", len(mix), "training lines")


if __name__ == "__main__":
    main()
