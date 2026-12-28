"""Word boxes from Ketab OCR's line reader: its CTC output says at which column each letter was read, so a word
spans from its first letter's column to its last. Ketab itself only gives line boxes; the reader's scan view
needs x0 and x1 for every word.

words(reader, gray, box) -> (text, [(word, x0, x1), ...], confidence, letters): page pixels, words in reading
order; confidence the mean of each letter's peak probability (as KetabOCR.recognize reports it); letters, for each
word, the [x0, x1] of each of its characters in reading order (None for a word with a left-to-right run), so a
later step that splits or joins words can give each piece the box of its own letters.
"""

import numpy as np
from ketab_ocr.bidi import logical_from_visual
from ketab_ocr.book.analyze import line_crop
from ketab_ocr.ocr import PAD_RIGHT, _round_up, preprocess, to_gray, trim_margins

MIRROR = str.maketrans("»)]}>", "«([{<")


def _trim_offset(gray: np.ndarray) -> int:
    """How many columns trim_margins cuts on the left (it is the same call preprocess makes)."""
    lo, hi = int(gray.min()), int(gray.max())
    if hi - lo < 40:
        return 0
    cols = np.flatnonzero((gray < (lo + hi) / 2).any(axis=0))
    rows = np.flatnonzero((gray < (lo + hi) / 2).any(axis=1))
    pad_h = max(2, int(round(1.5 * (rows[-1] + 1 - rows[0]))))
    return max(0, cols[0] - pad_h)


def words(reader, gray: np.ndarray, box) -> tuple[str, list[tuple[str, int, int]], float]:
    h = max(4.0, box[3] - box[1])
    cx0 = int(max(0, box[0] - 0.3 * h))
    crop = line_crop(gray, box)
    trimmed = trim_margins(to_gray(crop))
    left = cx0 + _trim_offset(to_gray(crop))
    inp = preprocess(crop, True, reader.line_height)
    scale = inp.shape[1] / trimmed.shape[1]
    width = _round_up(inp.shape[1] + PAD_RIGHT, 4)
    x = np.zeros((1, 1, reader.line_height, width), np.float32)
    x[0, 0, :, : inp.shape[1]] = inp
    logprobs, lengths = reader.session.run(None, {"image": x, "widths": np.array([inp.shape[1]], np.int64)})
    lp = logprobs[0, : lengths[0]]
    stride = inp.shape[1] / len(lp)
    best, prev, chars = lp.argmax(-1), 0, []  # (char, first frame, last frame, peak probability), left to right
    probs = np.exp(lp.max(-1))
    for t, k in enumerate(best):
        if k and k != prev:
            chars.append([reader.alphabet[k - 1], t, t, float(probs[t])])
        elif k:
            chars[-1][2] = t
            chars[-1][3] = max(chars[-1][3], float(probs[t]))
        prev = k
    conf = float(np.mean([c[3] for c in chars])) if chars else 0.0
    visual = "".join(c[0] for c in chars)
    text = logical_from_visual(visual.strip()).strip()

    def px(frame: float) -> int:
        return round(left + frame * stride / scale)

    tokens, cur = [], []
    for c in chars:
        if c[0] == " ":
            if cur:
                tokens.append(cur)
            cur = []
        else:
            cur.append(c)
    if cur:
        tokens.append(cur)
    boxed = [(logical_from_visual("".join(c[0] for c in tok)), px(tok[0][1]), px(tok[-1][2] + 1)) for tok in tokens]
    boxed = _snap(boxed, gray, box)
    letters = [_letters(tok, w, x0, x1, px) for tok, (w, x0, x1) in zip(tokens, boxed)]
    boxed.reverse()  # right to left on the page is reading order
    letters.reverse()
    ws = text.split()
    if [w for w, _, _ in boxed] == ws:
        return text, boxed, conf, letters
    # The line's own logical order can differ from word-by-word conversion: a left-to-right run (Latin, a number)
    # reverses its words, and brackets and guillemets mirror. Match each word to a piece with the same letters,
    # the nearest in order; if one has none, share the line out by letters instead.
    key = lambda t: "".join(sorted(t.translate(MIRROR)))
    free, out, lx = list(range(len(boxed))), [], []
    for i, w in enumerate(ws):
        cands = [j for j in free if key(boxed[j][0]) == key(w)]
        if not cands:
            break
        j = min(cands, key=lambda j: abs(j - i))
        free.remove(j)
        out.append((w, boxed[j][1], boxed[j][2]))
        lx.append(letters[j] if boxed[j][0] == w else None)
    else:
        return text, out, conf, lx
    n = sum(len(w) for w in ws) or 1
    x1, out = box[2], []
    for w in ws:
        x0 = x1 - (box[2] - box[0]) * len(w) / n
        out.append((w, round(x0), round(x1)))
        x1 = x0
    return text, out, conf, [None] * len(out)


def _letters(tok, word: str, x0: int, x1: int, px):
    """Each character's span, reading order. Edges between letters sit half-way between their CTC frames; the
    word's own (ink-snapped) edges close the ends. Only for a word read wholly right to left."""
    if "".join(c[0] for c in reversed(tok)) != word:
        return None
    cuts = [px((a[2] + 1 + b[1]) / 2) for a, b in zip(tok, tok[1:])]  # left to right
    edges = [x0, *cuts, x1]
    spans = [[max(x0, min(edges[i], x1)), max(x0, min(edges[i + 1], x1))] for i in range(len(tok))]
    return spans[::-1]


def _snap(boxed, gray: np.ndarray, box, gap: float = .12):
    """CTC fires near a letter's middle, so a word's span stops short of its ink: grow each edge over the ink
    next to it (gaps under `gap` line heights are dots and joins), never past half-way to the next word."""
    h = max(4, box[3] - box[1])
    band = gray[box[1]:box[3], :]
    if band.size == 0 or not boxed:
        return boxed
    lo, hi = int(band.min()), int(band.max())
    ink = (band < (lo + hi) / 2).any(axis=0) if hi - lo >= 40 else np.zeros(band.shape[1], bool)
    g = max(1, round(gap * h))
    out = []
    for i, (w, x0, x1) in enumerate(boxed):  # left to right here
        lim0 = box[0] if i == 0 else (boxed[i - 1][2] + x0) // 2
        lim1 = box[2] if i == len(boxed) - 1 else (x1 + boxed[i + 1][1]) // 2
        a = x0
        while a > lim0 and ink[max(lim0, a - g):a].any():
            a -= 1
        b = x1
        while b < lim1 and ink[b:min(lim1, b + g)].any():
            b += 1
        out.append((w, int(a), int(b)))
    return out
