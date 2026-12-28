"""Letters alone, how alike two lines are, and answers whose line numbers slipped."""
import difflib
import re

LET = lambda s: re.sub(r"[^\w]", "", s.replace("‌", "")).replace("ي", "ی").replace("ك", "ک").replace("ۀ", "ه").replace("ٔ", "").replace("_", "")
SIM = lambda a, b: difflib.SequenceMatcher(None, LET(a), LET(b), autojunk=False).ratio()


def realign(R, ans):
    """Some answers count a line the OCR lost and number the rest of the page past it: match such pages by their words.
    Returns {raw index: text} and the lines the OCR lost as (after, text)."""
    A = sorted(ans.items())
    n, m = len(A), len(R)
    best = [[(0, None)] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        for j in range(m + 1):
            c = (best[i - 1][j][0], "lost")
            if j:
                if best[i][j - 1][0] > c[0]: c = (best[i][j - 1][0], "skip")
                q = SIM(A[i - 1][1], R[j - 1])
                if q >= .55:
                    v = best[i - 1][j - 1][0] + q - .02 * abs(A[i - 1][0] - (j - 1))
                    if v > c[0]: c = (v, "match")
            best[i][j] = c
    i, j, hit = n, m, {}
    while i:
        w = best[i][j][1]
        if w == "match": hit[i - 1] = j - 1; i -= 1; j -= 1
        elif w == "skip": j -= 1
        else: i -= 1
    out, lost, prev = {}, [], (-1, -1)
    for k, (ai, t) in enumerate(A):
        if k in hit: out[hit[k]] = t; prev = (ai, hit[k])
        else:
            at = min(prev[1] + max(0, ai - 1 - prev[0]), len(R) - 1); lost.append((at, t)); prev = (ai, at)
    return out, lost
