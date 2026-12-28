"""Footnotes: found on the page's geometry, taken out of the running text, and tied to their number in it.

A footnote block is the run of lines at the foot of a page after a gap wider than the page's ordinary one (where
the printed rule sits), whose first line begins with a mark («۱–», «(۱)», «۱.», «*») and is set smaller or is
short. Each mark there starts a note; the lines after it, up to the next mark, are that note.

In the text, the number is usually glued to a word («هواست.۱», «بوده‌است۱.») or stands alone («(۱)», «۱»). It is
taken off the word, and the word points to its note. The OCR often misses the number, being so small: then the note
hangs off the end of the page's last full sentence, so it is not lost and no sentence is cut.

book.json: each page gets "notes": [{"m": mark, "t": text, "box": [x0, y0, x1, y1]}], and a word that carries a
note number gets a fourth element, the list of its notes' indexes on that page.
"""

import re

MARK = re.compile(r"^[(\[]?(\d{1,2}|\*)[)\]]?[-–—._:ـ]?$")
BRACKET = re.compile(r"^\(?(\d{1,2})(?: ?[)\-–—ـ.]| (?=\D{2,25}[:؛]))")
SHARED = re.compile(r"^\(?(\d{1,2}(?: و \d{1,2})+)(?= ?[)\-–—ـ.])")  # «۳ و ۴ و ۵. نام سه نوع خرما»: one note for three numbers
INSIDE = re.compile(r"^(.*[^\W\d_]\u200c?[»\"]?)(\d{1,2})(\u200c?)([^\W\d_].*)$")  # «تشاله۱‌ها»: the number before the ending
SUPER = str.maketrans("¹²³⁴⁵⁶⁷⁸⁹", "۱۲۳۴۵۶۷۸۹")
LETTERS = re.compile(r"[^\w]|[\d_ـ\u064b-\u0655]")  # what is not a letter
DASH = re.compile(r"^[-–—_:]+$")
PUNCT = re.compile(r"^[.،:؛!؟)»\]]+$")
GLUED = re.compile(r"^(.*?)\(?(\d{1,2}|\*)\)?([.،:؛!؟»\"]*)$")
ALONE = re.compile(r"^\(?(\d{1,2})\)?[.،]?$")
SENTENCE = re.compile(r"[.!؟?][»\")]*$")
FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def num(s: str) -> str:
    """A mark as shown: Persian digits, no brackets or dashes."""
    m = re.search(r"\d{1,2}|\*", s)
    return str(int(m.group())).translate(FA) if m and m.group() != "*" else "*"


def mark_of(line: dict):
    """The note mark that opens a line, or None. A left-to-right line (a French title) carries it at its end."""
    ws = line["words"]
    if len(ws) < 2:
        return None
    if MARK.match(ws[0][0]):
        return 0
    latin = sum(c.isascii() and c.isalpha() for w in ws for c in w[0])
    return len(ws) - 1 if latin > 3 and MARK.match(ws[-1][0]) else None


def split(page: dict) -> list[list[dict]]:
    """Take the footnote block off the foot of page["lines"]; return it as one list of lines per note."""
    L = page["lines"]
    if len(L) < 4:
        return []
    hs = sorted(l["box"][3] - l["box"][1] for l in L)
    H = hs[len(hs) // 2]
    gaps = [L[i + 1]["box"][1] - L[i]["box"][3] for i in range(len(L) - 1)]
    G = sorted(gaps)[len(gaps) // 2]
    for i in range(len(L) - 1, 0, -1):
        if L[i]["box"][1] < .6 * page["h"]:
            break
        if gaps[i - 1] > max(1.8 * G, G + .6 * H) and mark_of(L[i]) is not None:
            block = L[i:]
            small = sorted(l["box"][3] - l["box"][1] for l in block)[len(block) // 2] < .85 * H
            if small or len(block) <= 4:
                page["lines"] = L[:i]
                notes = []
                for l in block:
                    l.pop("f", None)
                    if mark_of(l) is not None or not notes:
                        notes.append([l])
                    else:
                        notes[-1].append(l)
                return notes
    return []


def numbered(page: dict) -> list[list[dict]]:
    """For a book whose notes open with «۱)» or «۱—» and are set as large as the text, with no wide gap over them ("notes":
    "bracket" in job.json): the lines at the foot from «۱)» on, when the marks after it count on 2, 3, ..."""
    L = page["lines"]
    first = lambda l: BRACKET.match(" ".join(w[0] for w in l["words"][:5]))
    for i in range(len(L) - 1, 0, -1):
        m = SHARED.match(" ".join(w[0] for w in L[i]["words"]))
        if m:
            nums = re.findall(r"\d+", m.group(1))
            rest = L[i]["words"][2 * len(nums) - 1:]
            page["lines"][i:i + 1] = [{**L[i], "words": [[n + ".", *L[i]["words"][0][1:]], *map(list, rest)]} for n in nums]
    for i in range(len(L) - 1, 0, -1):
        m = first(L[i])
        if not m or int(m.group(1)) != 1:
            continue
        marks = [int(k.group(1)) for k in map(first, L[i:]) if k]
        if L[i]["box"][1] < .4 * page["h"] or marks != list(range(1, len(marks) + 1)):
            return []
        block, page["lines"] = L[i:], L[:i]
        notes = []
        for l in block:
            l.pop("f", None)
            if first(l):
                w = l["words"][0]
                if not MARK.match(w[0]):  # «۱)ولم:» has its mark glued to the first word
                    k = BRACKET.match(w[0]).end()
                    l["words"][0:1] = [[w[0][:k], *w[1:]], [w[0][k:], *w[1:]]]
                notes.append([l])
            else:
                notes[-1].append(l)
        return notes
    return []


def text(lines: list[dict]) -> str:
    out = ""
    for w in (w[0] for l in lines for w in l["words"]):
        out += ("" if not out or PUNCT.match(w) else " ") + w
    return out


def build(lines: list[dict]) -> dict:
    """One note from its lines: the mark off its first line, and the dashes after it."""
    first = [list(w) for w in lines[0]["words"]]
    k = mark_of(lines[0])
    m = num(first.pop(k)[0]) if k is not None else "*"
    while first and DASH.match(first[0][0]):
        first.pop(0)
    box = [min(l["box"][0] for l in lines), min(l["box"][1] for l in lines),
           max(l["box"][2] for l in lines), max(l["box"][3] for l in lines)]
    return dict(m=m, t=text([dict(words=first)] + lines[1:]), box=box)


def settle(page: dict, notes: list[dict]) -> None:
    """Marks the OCR misread («۵» for «۱», «۶۰») become the page's own count, 1, 2, ...; a folio caught on the end of
    a note's last line comes off."""
    marks = [n["m"] for n in notes if n["m"] != "*"]
    if marks != [str(k).translate(FA) for k in range(1, len(marks) + 1)]:
        k = 0
        for n in notes:
            if n["m"] != "*":
                k += 1
                n["m"] = str(k).translate(FA)
    folio = str(page["n"]).translate(FA)
    for n in notes:
        if n["t"].endswith(" " + folio):
            n["t"] = n["t"][: -len(folio) - 1]


def link(page: dict, notes: list[dict]) -> int:
    """Point each note's number in the text to its note; return how many were found there."""
    words = [(l, i) for l in page["lines"] for i in range(len(l["words"]))]
    want = {n["m"]: k for k, n in enumerate(notes)}
    found = {}

    def tie(at, k):
        w = at[0]["words"][at[1]]
        while len(w) < 4:
            w.append([])
        if k not in w[3]:
            w[3].append(k)

    for l, i in words:
        l["words"][i][0] = l["words"][i][0].translate(SUPER)
        m = INSIDE.match(l["words"][i][0])
        if m and num(m.group(2)) in want and num(m.group(2)) not in found:
            joined = "" if m.group(1)[-1] in "»\"\u200c" else "\u200c"
            l["words"][i][0] = m.group(1) + joined + m.group(4)
            found[num(m.group(2))] = (l, i)
    # Glued to a word, or in brackets on its own.
    for l, i in words:
        w = l["words"][i]
        m = GLUED.match(w[0])
        if not m or (num(m.group(2)) not in want) or num(m.group(2)) in found:
            continue
        head = m.group(1)
        if head.endswith("("):
            head = head[:-1]
        if any(c.isalpha() for c in head):
            tail = m.group(3)
            w[0] = head + (tail[1:] if tail and head.endswith(tail[0]) else tail)
            found[num(m.group(2))] = (l, i)
        elif head == "" and w[0].startswith("(") and i > 0:
            found[num(m.group(2))] = (l, i - 1, "drop")
    # A bare number standing alone after a word.
    for l, i in words:
        m = ALONE.match(l["words"][i][0])
        if m and num(m.group(1)) in want and num(m.group(1)) not in found and i > 0:
            found[num(m.group(1))] = (l, i - 1, "drop")
    drops = sorted({(id(f[0]), f[1] + 1): f[0] for f in found.values() if len(f) == 3}.items(), key=lambda x: -x[0][1])
    for mk, f in found.items():
        tie(f[:2], want[mk])
    for (_, i), l in drops:
        del l["words"][i]

    # A number the OCR missed: the note opens with the word it explains («ولم: ...»), so it goes on that word.
    rest = [k for mk, k in want.items() if mk not in found]
    words = [(l, i) for l in page["lines"] for i in range(len(l["words"]))]
    bare = [LETTERS.sub("", l["words"][i][0]) for l, i in words]
    for k in list(rest):
        head = [LETTERS.sub("", w) for w in re.split(r"[:؛؟«»،,(.]", notes[k]["t"].replace("\u200c", " "))[0].split()]
        head = "".join(head)
        if not 2 <= len(head) <= 24 or len(notes[k]["t"]) < len(head) + 4:
            continue
        for a in range(len(words)):
            b = next((b for b in range(a, min(a + 4, len(words))) if "".join(bare[a:b + 1]) == head), None)
            if b is not None:
                tie(words[b], k)
                rest.remove(k)
                found[notes[k]["m"]] = words[b]
                break

    # The rest: after the page's last full sentence, else its last word.
    if rest and page["lines"]:
        ends = [(l, i) for l in page["lines"] for i, w in enumerate(l["words"]) if SENTENCE.search(w[0])]
        at = ends[-1] if ends else (page["lines"][-1], len(page["lines"][-1]["words"]) - 1)
        for k in rest:
            tie(at, k)
    return len(found)
