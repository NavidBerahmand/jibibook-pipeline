"""Compare finished books with their scans once more, page by page, starting from the finished text. "The site" here is
the clone of jibibook-texts (JIBIBOOK_TEXTS), where library/<id>/text.json is read and written.

The site's lines are the printed lines, so nothing is read again and the chapters, headings, paragraphs and footnote
marks set by hand stay as they are; only the words change.

    recheck.py cut [ID ...]     proof/<NNN>/: ocr.txt (the site's text) and the scans; then the proofreader, as after
                                batches.py, and check.py
    recheck.py apply [--moved] [--write]  what changes, into proof/changes.tsv and doubts.tsv; --write puts it into the site (once:
                                the line numbers are those of the text as it was cut)

In job.json a book has "scan": a PDF in pdf/<id>.pdf unless it names a folder of pNNN.png ("mirror": true to flip them).
fixes.json: {"book": {"page": {"i": "the whole line"}}}, null drops a line, "+i" adds one after line i; it wins over the
proofreader's answer.
"""
import collections
import difflib
import io
import json
import re
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image, ImageOps

from job import BOOKS, JOB, PDF, PROOF, ROOT, SITE, ids, load
from realign import LET as letters, SIM as sim, realign

PAGES, WORDS, DENSE = 5, 1500, 420
text_of = lambda l: l if isinstance(l, str) else l[0]


def site(b: str) -> dict:
    return json.loads((SITE / f"library/{b}/text.json").read_text(encoding="utf-8"))


def site_title(b: str) -> str:
    return site(b)["title"]


def listed(p: dict) -> list[str]:
    """A page as the proofreader sees it: its lines, then its footnotes, numbered on."""
    return [text_of(l) for l in p["lines"]] + [f'{n["m"]} {n["t"]}' for n in p.get("notes") or []]


def scan(b: str, n: int) -> Image.Image:
    src = BOOKS[b].get("scan")
    if src:
        im = Image.open((ROOT / src).resolve() / f"p{n:03d}.png")
        return ImageOps.mirror(im.convert("L")) if BOOKS[b].get("mirror") else im.convert("L")
    out = subprocess.run(["pdftoppm", "-r", "220", "-gray", "-png", "-f", str(n), "-l", str(n), str(PDF / f"{b}.pdf")], check=True, capture_output=True).stdout
    return Image.open(io.BytesIO(out)).convert("L")


def cut_page(job) -> None:
    b, n, dense, d = job
    im = scan(b, n)
    box = im.point(lambda v: 255 * (v < 140)).getbbox() or (0, 0, *im.size)
    im = im.crop((max(0, box[0] - 25), max(0, box[1] - 25), min(im.width, box[2] + 25), min(im.height, box[3] + 25)))
    h = im.height
    parts = [im] if not dense else [im.crop((0, 0, im.width, h // 2 + 50)), im.crop((0, h // 2 - 50, im.width, h))]
    for i, q in enumerate(parts):
        k = min(1.4, 1568 / q.height, 1568 / q.width)
        q.resize((max(1, round(q.width * k)), max(1, round(q.height * k))), Image.LANCZOS).save(d / f"p{n:03d}{'ab'[i] if dense else ''}.png")


def cut() -> None:
    PROOF.mkdir(exist_ok=True)
    index, jobs = load(PROOF / "index.json", {}), []
    done, k = {b for b, _ in index.values()}, max(map(int, index), default=0)
    for b in ids(sys.argv[2:]):
        if b in done:
            print(b, "is in proof/ already")
            continue
        book, chunks, size = site(b), [], 0
        for p in book["pages"]:
            w = sum(len(t.split()) for t in listed(p))
            if not w:
                continue
            cost = 2 if w > DENSE else 1
            if not chunks or sum(c for _, _, c in chunks[-1]) + cost > PAGES or size + w > WORDS:
                chunks.append([])
                size = 0
            chunks[-1].append((p, w, cost))
            size += w
        for ch in chunks:
            k += 1
            d = PROOF / f"{k:03d}"
            d.mkdir(exist_ok=True)
            index[d.name] = [b, [p["n"] for p, _, _ in ch]]
            (d / "ocr.txt").write_text(f"{book['title']}\n\n" + "\n\n".join(
                f"=== page {p['n']}\n" + "\n".join(f"[{i}] {t}" for i, t in enumerate(listed(p))) for p, _, _ in ch) + "\n", encoding="utf-8")
            jobs += [(b, p["n"], c == 2, d) for p, _, c in ch]
        print(b, len(chunks))
    with ProcessPoolExecutor(8) as pool:
        list(pool.map(cut_page, jobs, chunksize=4))
    (PROOF / "HOWTO.md").write_text((Path(__file__).parent / "RECHECK.md").read_text(encoding="utf-8"), encoding="utf-8")
    (PROOF / "index.json").write_text(json.dumps(index), encoding="utf-8")
    print(len(index), "batches,", len(jobs), "new pages")


def carry(old: str, new: str, marks: dict) -> dict:
    """Footnote marks sit on a word by its number: find the same word in the corrected line."""
    a, b, out = old.split(" "), new.split(" "), {}
    ops = difflib.SequenceMatcher(None, [letters(w) for w in a], [letters(w) for w in b], autojunk=False).get_opcodes()
    for i, v in marks.items():
        for tag, i0, i1, j0, j1 in ops:
            if i0 <= int(i) < i1:
                j = j0 + int(i) - i0 if tag == "equal" else j0 + round((int(i) - i0 + 1) / (i1 - i0) * (j1 - j0)) - 1
                out.setdefault(str(min(max(j, 0), len(b) - 1)), []).extend(v)
    return out


def apply() -> None:
    bad, doubts, changes, pages = [], [], [], collections.defaultdict(dict)
    fixes, books, moved, swapped = load(JOB / "fixes.json", {}), {}, [], []
    for k, (b, nums) in load(PROOF / "index.json", {}).items():
        f = PROOF / k / "answer.json"
        try:
            ans = {re.sub(r"\D", "", p).lstrip("0"): v for p, v in json.loads(f.read_text(encoding="utf-8")).items()}
        except (OSError, ValueError) as e:
            if f.exists() or "--write" in sys.argv:
                bad.append((k, b, type(e).__name__))
            continue
        book = books.setdefault(b, {p["n"]: p for p in site(b)["pages"]})
        # The site shows a chapter's title from the line's "ch", so the scan seems to have a line the text lacks.
        titles = {letters(site_title(b))} | {letters(l[2]["ch"]) for p in book.values() for l in p["lines"]
                                             if not isinstance(l, str) and len(l) > 2 and isinstance(l[2].get("ch"), str)}
        for n in nums:
            v = ans.get(str(n))
            if v is None:
                bad.append((k, b, n, "page not answered"))
                continue
            L = listed(book[n])
            new = {int(re.sub(r"\D", "", str(i))): " ".join(str(t).split()) for i, t in (v.get("lines") or {}).items()}
            add = collections.defaultdict(list)
            if any(i >= len(L) or (len(letters(t)) > 3 and sim(L[i], t) < .5) for i, t in new.items()):
                new, lost = realign(L, new)
                moved.append(f"{b} p{n} ({k}) lost {lost} missing {v.get('missing')} drop {v.get('drop')}")
                for i, t in lost:
                    add[i].append(t)
            for m in v.get("missing") or []:
                if letters(m.get("text", "")) and letters(m["text"]) not in titles:
                    add[int(m["after"])].append(" ".join(m["text"].split()))
            for i in v.get("drop") or []:
                new[int(i)] = None
            for i, t in fixes.get(b, {}).get(str(n), {}).items():
                if i.startswith("+"):
                    add[int(i[1:])] = [] if t is None else [t] if isinstance(t, str) else t
                else:
                    new[int(i)] = t
            fixed = {int(i) for i in fixes.get(b, {}).get(str(n), {}) if not i.startswith("+")}
            for i, t in list(new.items()):
                if t == "":  # a broken word's second part, now whole on the line before
                    new[i] = t = None
                if i >= len(L) or (t and i not in fixed and len(letters(L[i])) > 5 and sim(L[i], t) < .5):
                    bad.append((k, b, n, i, "does not fit its line", L[i] if i < len(L) else "", "→", t))
                    del new[i]
                elif t is None or letters(t) != letters(L[i]):
                    changes.append((b, n, i, L[i], t or "-"))
            for i, ts in add.items():  # a "missing" line that stands elsewhere on the page stood out of its order
                for t in ts:
                    at = [j for j, x in enumerate(L) if len(letters(t)) > 3 and sim(x, t) > .93 and new.get(j, x) is not None]
                    if len(at) == 1 and at[0] < len(book[n]["lines"]) and len(flags(book[n]["lines"][at[0]])[2]) == 0:
                        new[at[0]] = None
                        swapped.append((b, n, at[0], i, t[:60]))
            changes += [(b, n, i, "+", t) for i, ts in add.items() for t in ts]
            doubts += [(b, n, d.get("i"), d.get("kind"), d.get("note")) for d in v.get("doubts") or []]
            pages[b][n] = (new, add)
    for name, rows in (("changes", changes), ("doubts", doubts)):
        (PROOF / f"{name}.tsv").write_text("\n".join("\t".join(map(str, r)) for r in rows), encoding="utf-8")
    print(len(bad), "problems")
    for x in bad[:40]:
        print(" ", *x)
    print(len(moved), "pages renumbered")
    for x in moved if "--moved" in sys.argv else []:
        print("  ", x)
    print(len(swapped), "lines put back in their order")
    for x in swapped if "--moved" in sys.argv else []:
        print("  ", *x)
    print(len(changes), "letter changes", dict(collections.Counter(c[0] for c in changes)), dict(collections.Counter(d[3] for d in doubts)))
    if "--write" in sys.argv:
        for b in pages:
            write(b, pages[b])


def tidy_line(t: str) -> str:
    t = re.sub(r"(?<![\w\u200c])(ن?می) (?!که|بزنیم)(?=\w)", "\\1\u200c", t).translate(str.maketrans("يك", "یک"))
    return t if re.search("[A-Za-z]", t) else t.translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))


def flags(line) -> tuple[str, str, dict]:
    return (line, "", {}) if isinstance(line, str) else (line[0], line[1], line[2] if len(line) > 2 else {})


def added(texts: list[str], out: list) -> None:
    """Lines the text had lost, after the last line of out: in its paragraph, or its verse, and a lone number centred."""
    for t in texts:
        t, f = tidy_line(t), ""
        if not t.strip():
            continue
        if re.fullmatch(r"[\d۰-۹]+[.—-]?", t):
            f = "c"
        elif out and "h" in out[-1][1]:
            f = "h"
        elif out and "e" in out[-1][1]:
            out[-1][1], f = out[-1][1].replace("e", ""), "e"
        out.append([t, f, {}])


def write(b: str, answers: dict) -> None:
    book = site(b)
    for p in book["pages"]:
        if p["n"] not in answers:
            continue
        new, add = answers[p["n"]]
        out, n = [], len(p["lines"])
        added(add.get(-1, []), out)
        for i, l in enumerate(p["lines"]):
            old, f, more = flags(l)
            t = new.get(i, old)
            if t is not None and not t.strip():
                t = None
            if t is None and (more.get("ch") or more.get("n")):
                sys.exit(f"{b} p{p['n']} line {i} is dropped but carries a chapter or a footnote: {old}")
            if t is not None:
                t = tidy_line(t)
                if more.get("n"):
                    more = {**more, "n": carry(old, t, more["n"])}
                if more.get("ch") and letters(more["ch"]) == letters(old) != letters(t):
                    print(f"  title, {b} p{p['n']}: {more['ch']} → {t}")
                    more = {**more, "ch": re.sub(r"[\d۰-۹]", "", t).strip(" .:")}
                out.append([t, f, more])
            elif out:  # the paragraph's edges stay where they were
                if "e" in f and "e" not in out[-1][1]:
                    out[-1][1] += "e"
            added(add.get(i, []), out)
        if not p.get("notes"):  # numbered past the page's end
            for i in sorted(i for i in add if i >= n):
                added(add.pop(i), out)
        for i in sorted(i for i in add if i >= n and add[i]):  # after a footnote: more of it
            note = p["notes"][min(i - n, len(p["notes"]) - 1)]
            new[n + p["notes"].index(note)] = " ".join([note["m"], (new.get(i) or note["t"]).removeprefix(note["m"]).strip(), *add[i]])
            print(f"  footnote, {b} p{p['n']}: + {' '.join(add[i])}")
        p["lines"] = [[t, f, more] if more else [t, f] if f else t for t, f, more in out]
        for j, note in enumerate(p.get("notes") or []):
            t = new.get(n + j)
            if t:
                note["t"] = tidy_line(t.removeprefix(note["m"]).strip(" ـ-—.)("))
    (SITE / f"library/{b}/text.json").write_text(json.dumps(book, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("written", b)


if __name__ == "__main__":
    {"cut": cut, "apply": apply}[sys.argv[1]]()
