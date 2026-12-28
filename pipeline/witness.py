"""A typed copy of a book as a second witness: only the lines where the scan's OCR and the copy differ go to the proofreader.

A typed copy drops and changes words, so its text never enters the book. A line is settled when the OCR of the scan and
the copy have the same letters and the same marks, two readings made apart from each other; the copy then only gives the
spaces between its words. All other lines are cut out of the scan and proofread as usual. Run it in place of batches.py,
after stops.py. In job.json: "typed": a JSON file in the job's folder, {"page of the copy": ["line", ...]}, pages in order.

Writes proof/<NNN>/ (ocr.txt and pNNN.png with the lines to read), proof/HOWTO-TYPED.md for these folders, and
proof/settled-<id>.json, the lines apply.py takes as they are.
usage: witness.py ID [ID ...]
"""
import bisect
import collections
import difflib
import json
import re
import sys

from PIL import Image, ImageDraw

from batches import SKIP_ROLES, text_of
from edits import pages_of
from job import AUTHOR, BOOKS, JOB, LIB, PROOF, ROOT, SITE, load
from persian import ZWNJ, persian

SIZE = 9  # pages a folder: about as much to read as five whole pages
WORD = r"[\w\u200c\u0654\u064b]+"
NOTE = """Only some lines of each page are here: `ocr.txt` numbers them [i], and the image shows the same lines, cut from the scan one
under another, each with its number i at the left. The rest of the page is settled; never report it missing. Under some lines
stands "typed:", the same passage in a retyped copy that drops and changes words and marks and modernises spellings: it is only a
second reading that shows where to look. The scan alone decides, for words, spellings and punctuation.

"""


def letters(s: str) -> str:
    return "".join(re.findall("[\u0621-\u063a\u0641-\u064a\u067e\u0686\u0698\u06a9\u06af\u06cc\u06f0-\u06f9]", persian(s)))


def marks(s: str) -> str:
    return re.sub("\\s|\u200c|\u0640", "", persian(s)).replace("…", "...").replace("—", "-").replace("–", "-")


class Copy:
    """The typed copy as one string of letters, with the words that stand on them."""
    def __init__(self, pages: dict):
        self.words, self.text = [], ""
        for line in (l for n in pages for l in pages[n]):
            for w in line.split():
                if letters(w):
                    self.words.append([len(self.text), w])
                    self.text += letters(w)
                elif self.words:
                    self.words[-1][1] += " " + w if w in "-–—" else w
        self.at = [a for a, _ in self.words]

    def place(self, page: str) -> dict:
        """Letter of the page -> letter of the copy; empty when the page is not in it."""
        votes = collections.Counter()
        for i in range(0, len(page) - 14, 7):
            k = self.text.find(page[i:i + 14])
            if k >= 0 and self.text.find(page[i:i + 14], k + 1) < 0:
                votes[(k - i) // 300] += 1
        if not votes:
            return {}
        c = votes.most_common(1)[0][0] * 300
        lo = max(0, c - 500)
        part = self.text[lo:c + len(page) + 1200]
        return {a + k: lo + b + k for a, b, n in difflib.SequenceMatcher(None, page, part, autojunk=False).get_matching_blocks() for k in range(n)}

    def passage(self, ks: list[int]) -> str:
        return " ".join(w for _, w in self.words[bisect.bisect_right(self.at, min(ks)) - 1:bisect.bisect_right(self.at, max(ks))])


def habits(texts) -> dict:
    """How words are spaced: letters -> the ways they are set (joined, half-spaced, apart) and how often."""
    seen = collections.defaultdict(collections.Counter)
    for s in texts:
        w = re.findall(WORD + r"|[^\w\s]", s)
        for a in w:
            seen[a.replace(ZWNJ, "")][a] += 1
        for a, b in zip(w, w[1:]):
            if a[-1].isalpha() and b[0].isalpha():
                seen[(a + b).replace(ZWNJ, "")][f"{a} {b}"] += 1
    return seen


def site_texts():
    for f in SITE.glob("library/*/text.json"):
        for p in json.loads(f.read_text(encoding="utf-8")).get("pages", []):
            for l in p.get("lines", []):
                yield l if isinstance(l, str) else l[0]


def space(s: str, own: dict, others: dict) -> str:
    """The spacing the proofreader gave the same words elsewhere in this book, or else the other books of the site."""
    s = re.sub(r"(?<!\S)(ن?می) (?=\w)", "\\1" + ZWNJ, s)
    s = re.sub(r"(?<=\w) (ها|های|هایی|هائی|هایش|هایم|هایت|هایمان|هایشان|هاشان|هامان|هاتان)(?!\w)", ZWNJ + r"\1", s)
    s = re.sub(r"(?<=ه) (ای|ام|اش|ات|اند|ایم|اید)(?!\w)", ZWNJ + r"\1", s)

    def best(now: str) -> str:
        for seen, least in ((own, 2), (others, 5)):
            c = seen.get(now.replace(ZWNJ, "").replace(" ", ""))
            if c:
                way, n = c.most_common(1)[0]
                if n >= least and n >= 3 * c.get(now, 0):
                    return way
                if c.get(now, 0) >= least:
                    return now
        return now

    t, out, i = s.split(), [], 0
    while i < len(t):
        m = re.match(rf"^(\W*)({WORD})(\W*)$", t[i])
        n = re.match(rf"^({WORD})(\W*)$", t[i + 1]) if m and not m[3] and i + 1 < len(t) else None
        if n and " " not in (b := best(f"{m[2]} {n[1]}")):
            out.append(m[1] + b + n[2])
            i += 2
            continue
        out.append(m[1] + best(m[2]) + m[3] if m else t[i])
        i += 1
    return " ".join(out)


def cut(book: str, pages: list, picked: dict, d) -> None:
    for p in pages:
        if not picked[p["n"]]:
            continue
        im = Image.open(LIB / book / p["img"]).convert("L")
        strips = []
        for i in picked[p["n"]]:
            x0, y0, x1, y1 = p["lines"][i]["box"]
            strips.append((i, im.crop((max(0, x0 - 14), max(0, y0 - 7), min(im.width, x1 + 14), min(im.height, y1 + 7)))))
        out = Image.new("L", (max(s.width for _, s in strips) + 60, sum(s.height + 6 for _, s in strips)), 255)
        y, draw = 0, ImageDraw.Draw(out)
        for i, s in strips:
            draw.text((4, y + 8), str(i), font_size=22, fill=0)
            out.paste(s, (out.width - s.width, y))
            y += s.height + 6
        k = min(1.4, 1960 / im.height, 1960 / out.height)
        out.resize((round(out.width * k), round(out.height * k)), Image.LANCZOS).save(d / f"p{p['n']:03d}.png")


def main() -> None:
    PROOF.mkdir(exist_ok=True)
    index = load(PROOF / "index.json", {})
    for book in sys.argv[1:]:
        if book in {b for b, _ in index.values()}:
            print(book, "is in proof/ already")
            continue
        copy = Copy(json.loads((JOB / BOOKS[book]["typed"]).read_text(encoding="utf-8")))
        raw = json.loads((LIB / book / "raw.json").read_text(encoding="utf-8"))
        out = pages_of(BOOKS[book].get("skip", []))
        P = [p for p in raw["pages"] if p["n"] not in out and any(l["role"] not in SKIP_ROLES for l in p["lines"])]
        settled, picked, shown, total = {}, {}, {}, 0
        for p in P:
            page, lines = "", []
            for i, l in enumerate(p["lines"]):
                if l["role"] not in SKIP_ROLES:
                    lines.append((i, text_of(l), len(page)))
                    page += letters(text_of(l))
            where, done = copy.place(page), {}
            total += len(lines)
            shown[p["n"]] = []
            for i, t, a in lines:
                n, typed = len(letters(t)), ""
                ks = [where[k] for k in range(a, a + n) if k in where]
                if ks and max(ks) - min(ks) < n + 40:
                    typed = copy.passage(ks)
                    if typed.endswith((" -", " –")):  # the dash that opens the next speech
                        typed = typed[:-2]
                    if re.match(r"\s*[-–—ـ]", t) and typed[:1] not in "-–—":
                        typed = "- " + typed
                if n > 3 and typed and marks(typed) == marks(t):
                    done[i] = re.sub(r"^[-–] ?", "— ", typed)
                else:
                    differs = typed and letters(typed) != letters(t)
                    shown[p["n"]].append(f"[{i}] {persian(t)}" + (f"\n    typed: {typed}" if differs else ""))
                    picked.setdefault(p["n"], []).append(i)
            picked.setdefault(p["n"], [])
            settled[p["n"]] = done
        b = max(map(int, index), default=0)
        for k in range(0, len(P), SIZE):
            b += 1
            d, chunk = PROOF / f"{b:03d}", P[k:k + SIZE]
            d.mkdir(exist_ok=True)
            index[d.name] = [book, [p["n"] for p in chunk]]
            (d / "ocr.txt").write_text(f"{raw['title']}\n\n" + "\n\n".join(f"=== page {p['n']}\n" + "\n".join(shown[p["n"]]) for p in chunk) + "\n", encoding="utf-8")
            cut(book, chunk, picked, d)
        (PROOF / f"settled-{book}.json").write_text(json.dumps(settled, ensure_ascii=False), encoding="utf-8")
        (PROOF / "index.json").write_text(json.dumps(index), encoding="utf-8")
        howto = (ROOT / "pipeline/PROOFREAD.md").read_text(encoding="utf-8").replace("{author}", AUTHOR)
        (PROOF / "HOWTO-TYPED.md").write_text(howto.replace("Read every line on the image", NOTE + "Read every line on the image", 1), encoding="utf-8")
        print(book, total, "lines,", sum(map(len, picked.values())), "to the proofreader;", b, "folders in all")


if __name__ == "__main__":
    main()
