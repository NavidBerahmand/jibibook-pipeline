"""From a book's reading (raw.json) and the proofreader's answers to the reader's clean text (book.json, text.json),
with a report of everything left out. Nothing is lost: raw.json and the page images stay, so this can run again in
a second.

usage: tidy.py [ID ...]

Rules:
  roles          running heads, folios, ornaments and text inside pictures are left out by Ketab's role for the line;
                 a page left with nothing but a heading keeps it: that is a chapter's title page
  stray marks    a line with fewer than two letters or digits («ز», «x»)
  low confidence a short line Ketab is unsure of; a full-width line is kept however unsure, so a faint line of text
                 is never dropped whole
  running head   a first or last line that reads the same as the running head of three or more pages
  front matter   before the first three full pages in a row: pages with no paragraph of text, unless front.json names them
Then front.json (edits.py) puts in what was set by hand: pages left out, chapters, headings, the subtitle.
Every letter read is accounted for (coverage.py): kept, or left out with a reason; pages that lost text without one
are flagged. Flags in library/report.tsv mark books worth a look by hand.
"""

import json
import re
import sys
from collections import Counter

import sections
from bilevel import compact
import coverage
import edits
import notes as fn
from job import ANSWERS, BOOKS, JOB, LIB, ids, load
from lock import shared_files, write_atomic
from persian import persian
from slim import slim

MIN_CONF = .8      # the older reader's mean per-letter confidence; real lines sit above .84 in 99% of cases
KETAB_MIN_CONF = .9  # Ketab's: text lines sit at .95 and up, ornament rules and garbled folios below .9
KETAB_JUNK = .6    # below this a Ketab line is a printed ornament read as letters («وهموووههچ»), however wide
BY_ROLE = {"header": "running head", "pagenum": "folio", "other": "ornament", "figure_text": "picture text",
           "proof_drop": "not text (proofreading)"}
DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
SHORT = .6         # of a full line's width
PROSE = .75        # a line at least this share of full width is set as running text
FLAG_LINES = .01   # flag a book when more than 1% of its body lines were left out
FLAG_FRONT = 12    # or when more than this many front pages were left out


def text_of(line: dict) -> str:
    return " ".join(w[0] for w in line["words"])


def key(s: str) -> str:
    return s.replace(" ", "").replace("‌", "")


def width(line: dict) -> float:
    return line["box"][2] - line["box"][0]


def spread(text: str, box: list) -> list:
    """Words of a corrected line, given widths in proportion to their letters, right to left across the box."""
    parts = text.split()
    total = sum(len(t) for t in parts) + len(parts) - 1 or 1
    x, step, out = box[2], (box[2] - box[0]) / total, []
    for t in parts:
        w = len(t) * step
        out.append([t, round(x - w), round(x)])
        x -= w + step
    return out


PUNCT = "،؛:.؟!»)"  # no space before these
DASHES = {"-", "ـ", "–", "−"}


def tidy_punct(words: list) -> list:
    """A proofread line's spacing round punctuation: none before ، ؛ : . ؟ ! » ), and dashes standing alone as «—»."""
    out = []
    for w in words:
        if not w[0]:
            continue
        t = "—" if w[0] in DASHES else w[0]
        if out and t and all(c in PUNCT for c in t):
            out[-1] = [out[-1][0] + t, out[-1][1] if w[1] > out[-1][1] else w[1], out[-1][2]]
            continue
        out.append([t, w[1], w[2]])
    return out


def restore(lines: list, back: list) -> None:
    """Lines the OCR took for running heads go back into the body. A speaker's name stands in the row of the speech it
    opens, to the right of it, so it goes before that line whatever the order they were read in."""
    mid = lambda l: (l["box"][1] + l["box"][3]) / 2
    for l in back:
        l["role"] = "body"
    for l in back:
        mate = next((m for m in lines if m is not l and m["role"] in ("body", "heading", "footnote") and m["box"][0] < l["box"][0]
                     and abs(mid(m) - mid(l)) < .5 * (l["box"][3] - l["box"][1])), None)
        if mate:
            lines.remove(l)
            lines.insert(lines.index(mate), l)


def proofread(raw: dict) -> int:
    """Apply answers/<id>.json (apply.py) to raw in memory; raw.json stays as read."""
    for p in raw["pages"]:  # Arabic letter and digit forms as Persian, in every book, edited or not
        for l in p["lines"]:
            for w in l["words"]:
                w[0] = persian(w[0])
    path = ANSWERS / f"{raw['id']}.json"
    if not path.exists():
        return 0
    answers, n = json.loads(path.read_text(encoding="utf-8"))["pages"], 0
    for p in raw["pages"]:
        a = (answers.get(str(p["n"])) or {}).get("answer")
        if not a:
            continue
        lines, p["seen"] = p["lines"], True
        for c in a["lines"]:
            if 0 <= c["i"] < len(lines):
                l = lines[c["i"]]
                l["words"] = spread(c["text"], l["box"]); l.pop("lx", None); n += 1
        for i in a["drop"]:
            if 0 <= i < len(lines):
                lines[i]["role"] = "proof_drop"
        back = [lines[i] for i in a.get("keep", [])]
        # Last first, so that several lines missing after the same one keep their order.
        for m in reversed(sorted(a["missing"], key=lambda m: m["after"])):
            i = max(-1, min(m["after"], len(lines) - 1))
            above, below = (lines[i] if i >= 0 else None), (lines[i + 1] if i + 1 < len(lines) else None)
            ref = above or below
            if ref is None:
                continue
            h = ref["box"][3] - ref["box"][1]
            y0 = above["box"][3] if above else below["box"][1] - h
            y1 = below["box"][1] if below and above else y0 + h
            box = [min(l["box"][0] for l in lines), y0, max(l["box"][2] for l in lines), max(y1, y0 + 1)]
            lines.insert(i + 1, dict(box=box, conf=1.0, role="body", words=spread(m["text"], box)))
            n += 1
        restore(lines, back)
        for l in lines:
            l["words"] = tidy_punct(l["words"])
    raw["proofread"] = n
    return n


def layout(lines: list[dict], guess_head: bool = True) -> dict:
    """Split a page into running head, body and folio, and mark where body paragraphs begin and end.

    Head: the top row when it holds two boxes (folio and title, as in Boof-e Kour) or one short centred
    box. Folio: a short centred last row. A line indented from the right starts a paragraph; one that
    stops short of the left margin ends it; both and centred is a heading such as «پایان».
    """
    if not lines:
        return dict(head=[], body=[], foot=[])
    hs = sorted(l["box"][3] - l["box"][1] for l in lines)
    h = hs[len(hs) // 2]
    ws = sorted(width(l) for l in lines)
    full = ws[int(len(ws) * .75)]
    row = lambda l, m: abs((l["box"][1] + l["box"][3]) / 2 - (m["box"][1] + m["box"][3]) / 2) < .5 * h
    short = lambda l: width(l) < .55 * full
    xs0 = sorted(l["box"][0] for l in lines if not short(l)) or [0]
    xs1 = sorted(l["box"][2] for l in lines if not short(l)) or [0]
    left, right = xs0[len(xs0) // 2], xs1[len(xs1) // 2]
    # A page of dialogue: most full lines open a paragraph, so the middle edge is the indent, not the margin. The margin is
    # then the outermost edge that two or more lines share.
    edges = sorted((l["box"][2] for l in lines), reverse=True)
    margin = next((a for a, b in zip(edges, edges[1:]) if a - b < .3 * h), right)
    indent = right if 1.1 * h < margin - right < 2.5 * h else None
    if indent:
        right = margin
    centred = lambda l: short(l) and abs((l["box"][0] + l["box"][2]) / 2 - (left + right) / 2) < .1 * full

    top = [l for l in lines if row(l, lines[0])]
    head = [] if not guess_head else top if (len(top) >= 2 and all(short(l) for l in top)) or (len(top) == 1 and centred(top[0]) and len(lines) > 3) else []
    rest = [l for l in lines if l not in head]
    foot = [] if not guess_head else [rest[-1]] if len(rest) > 3 and centred(rest[-1]) and len(rest[-1]["words"]) <= 3 else []
    body = [l for l in rest if l not in foot]
    prev = None
    for l in body:
        s = l["box"][2] < right - 1.0 * h
        if s and indent and l["box"][2] >= indent - h and prev and "e" not in prev["f"] and not l["words"][0][0].startswith(("—", "ـ", "«")) and re.search(r"[\w،]$", prev["words"][-1][0]):
            s = False  # the line before runs to the end of the measure in mid-sentence: a bent edge, no indent
        e = l["box"][0] > left + 1.2 * h
        l["f"] = "c" if l.pop("section", False) or s and e and centred(l) and not (indent and abs(l["box"][2] - indent) < .5 * h) else ("s" if s else "") + ("e" if e else "")
        prev = l
    return dict(head=head, body=body, foot=foot)


def tidy(raw: dict) -> tuple[dict, list[tuple], dict]:
    """raw.json -> (book, left out as (page, rule, text), counts)."""
    out, gone = [], []
    ketab = raw.get("engine") == "ketab"
    min_conf = KETAB_MIN_CONF if ketab else MIN_CONF
    ws = sorted(width(l) for p in raw["pages"] for l in p["lines"]) or [1]
    full = ws[int(len(ws) * .75)]  # a full line of running text, book-wide

    numbered = {} if BOOKS.get(raw.get("id"), {}).get("no_sections") else sections.find(raw)
    for p in raw["pages"]:
        kept = []
        rights = sorted(l["box"][2] for l in p["lines"] if width(l) >= PROSE * full)
        right = rights[len(rights) // 2] if len(rights) >= 3 else None
        hs = sorted(l["box"][3] - l["box"][1] for l in p["lines"]) or [0]
        tail = lambda l: right is not None and abs(l["box"][2] - right) < hs[len(hs) // 2]  # end of a paragraph
        for l in p["lines"]:
            t = text_of(l)
            if (p["n"], id(l)) in numbered:
                kept.append(dict(box=l["box"], words=[[str(numbered[p["n"], id(l)]).translate(DIGITS), *l["words"][0][1:]]], section=True))
            elif t == "***":  # a break between sections, set by hand (fixes.json) for the print's ornament
                kept.append(dict(box=l["box"], words=[list(w) for w in l["words"]], section=True))
            elif l.get("role") in BY_ROLE:
                gone.append((p["n"], BY_ROLE[l["role"]], t))
            elif sum(c.isalnum() for c in t) < 2 and not (p.get("seen") and t.endswith("...") and t[0].isalpha()):  # «و...»
                gone.append((p["n"], "stray mark", t))
            elif p.get("seen"):  # the proofreader saw this line and let it stand: the OCR's doubts no longer count
                kept.append(dict(box=l["box"], words=[list(w) for w in l["words"]], **({"lx": l["lx"]} if "lx" in l else {})))
            elif ketab and l["conf"] < KETAB_JUNK:
                gone.append((p["n"], "low confidence", t))
            elif l["conf"] < min_conf and width(l) < SHORT * full and (key(t).isdigit() or not tail(l)):
                gone.append((p["n"], "low confidence", t))
            else:
                kept.append(dict(box=l["box"], words=[list(w) for w in l["words"]], **({"lx": l["lx"]} if "lx" in l else {})))
        mid = lambda l: (l["box"][1] + l["box"][3]) / 2
        for l in [l for l in kept if l.get("section")]:  # Ketab lists what it takes for a folio last
            rest = [k for k in kept if k is not l]
            rest.insert(next((i for i, k in enumerate(rest) if mid(k) > mid(l)), len(rest)), l)
            kept = rest
        if ketab and not kept:
            # A page of nothing but a chapter title (display type, often also the running head of the pages after
            # it) keeps that title rather than going blank.
            titles = [l for l in p["lines"] if l.get("role") in ("heading", "header") and l["conf"] >= KETAB_JUNK
                      and sum(c.isalpha() for c in text_of(l)) >= 3]
            if titles:
                gone[:] = [g for g in gone if not (g[0] == p["n"] and g[2] in {text_of(l) for l in titles})]
                kept = [dict(box=l["box"], words=[list(w) for w in l["words"]]) for l in titles]
        L = layout(kept, guess_head=not ketab)
        out.append(dict(n=p["n"], img=p["img"], w=p["w"], h=p["h"], lines=L["body"],
                        head=[text_of(l) for l in L["head"] + L["foot"]]))

    seen = Counter(key(h) for p in out for h in p["head"])
    heads = {h for h, k in seen.items() if k >= 3 and not h.isdigit()}
    for p in out:
        for end in (0, -1):
            while p["lines"] and key(text_of(p["lines"][end])) in heads:
                gone.append((p["n"], "running head", text_of(p["lines"].pop(end))))

    counts = sorted(len(p["lines"]) for p in out) or [0]
    is_full = lambda p: len(p["lines"]) >= .5 * counts[len(counts) // 2]
    start = next((i for i in range(len(out)) if all(is_full(p) for p in out[i:i + 3])), 0)
    prose = lambda p: sum(width(l) >= PROSE * full for l in p["lines"]) >= 2
    pages, front = [], 0
    named = edits.named(load(JOB / "front.json", {}).get(raw["id"], {}))
    for i, p in enumerate(out):
        if i < start and not prose(p) and p["lines"] and p["n"] not in named:
            front += 1
            gone += [(p["n"], "front matter", text_of(l)) for l in p["lines"]]
        elif p["lines"]:
            how = BOOKS.get(raw["id"], {})
            p["notes"] = [] if raw.get("no_notes") or how.get("no_notes") else fn.numbered(p) if how.get("notes") == "bracket" else fn.split(p)
            pages.append(p)
    # Text lost from the reading pages: a line of three or more letters and no digits (digits mean a folio,
    # however garbled: «ح۳۰ک»). Running heads and front matter are not text lost.
    shown = {p["n"] for p in pages}
    words_like = lambda t: sum(c.isalpha() for c in t) >= 3 and not any(c.isdigit() for c in t)
    body_gone = sum(pg in shown and r in ("stray mark", "low confidence") and words_like(t) for pg, r, t in gone)
    n = dict(scanned=len(out), pages=len(pages), lines=sum(len(p["lines"]) for p in pages),
             gone=len(gone), body_gone=body_gone, front=front, notes=sum(len(p["notes"]) for p in pages))
    n["flag"] = "; ".join(x for x in (
        f"{body_gone} text lines left out" if body_gone > FLAG_LINES * max(n["lines"], 1) else "",
        f"{front} front pages left out" if front > FLAG_FRONT else "",
    ) if x)
    return dict(id=raw["id"], title=raw["title"], author=raw["author"], pages=pages), gone, n


def run_all(ids: list[str]) -> None:
    raws = {i: json.loads((LIB / i / "raw.json").read_text(encoding="utf-8")) for i in ids}
    for r in raws.values():
        proofread(r)
    tidied = {i: tidy(r) for i, r in raws.items()}
    for i in ids:
        book, gone, n = tidied[i]
        n["notes_tied"] = 0
        for p in book["pages"]:
            groups = p.pop("notes")
            for l in [*p["lines"], *(l for g in groups for l in g)]:
                l.pop("lx", None)  # letter positions are not published
            if groups:
                p["notes"] = [fn.build(g) for g in groups]
                fn.settle(p, p["notes"])
                n["notes_tied"] += fn.link(p, p["notes"])
        write(raws[i], book, gone, n)


def close_dashes(book: dict) -> None:
    """A speech opened with a dash and closed with a lone » (an old printing habit): the » goes. job.json "dash"."""
    depth = None
    for l in (l for p in book["pages"] for l in p["lines"]):
        t = " ".join(w[0] for w in l["words"])
        if t.startswith("—"):
            depth = 0
        if depth is None:
            continue
        depth += t.count("«") - t.count("»")
        if depth < 0:
            depth = None
            if t.endswith("»") and len(l["words"][-1][0]) > 1:
                l["words"][-1][0] = l["words"][-1][0][:-1]


def write(raw: dict, book: dict, gone: list, n: dict) -> None:
    book_id, d = raw["id"], LIB / raw["id"]
    cov = coverage.check(raw, book, gone)
    if cov["pages"]:
        n["flag"] = "; ".join(x for x in (n["flag"], f"{len(cov['pages'])} pages lost text silently") if x)
    # Front matter, chapters and the imprint, set by hand in front.json.
    book = edits.apply(json.loads(compact(book)), load(JOB / "front.json", {}).get(book_id, {}))
    if BOOKS[book_id].get("dash"):
        close_dashes(book)
    (d / "book.json").write_text(compact(book), encoding="utf-8")
    (d / "text.json").write_text(json.dumps(slim(book), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    lines = [f"{raw['title']} ({book_id})",
             f"pages: {n['scanned']} scanned, {n['pages']} in the reader; {n['front']} front pages left out",
             f"lines: {n['lines']} in the reader, {n['gone']} left out ({n["body_gone"]} of them words from the reading pages; the rest folios, running heads, front matter)",
             f"footnotes: {n['notes']}, {n['notes_tied']} tied to their number in the text, the rest to the end of their page",
             *coverage.report_lines(cov),
             f"CHECK: {n['flag']}" if n["flag"] else "no flags", "", "left out:"]
    lines += [f"p{pg:<4} {rule:<15} {t}" for pg, rule, t in gone]
    (d / "report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    with shared_files():
        idx_path = LIB / "index.json"
        idx = json.loads(idx_path.read_text()) if idx_path.exists() else []
        entry = dict(id=book_id, title=raw["title"], author=raw["author"], pages=n["pages"])
        # Catalogue fields written by hand (series number, shelf, blurb, edition) survive a rebuild.
        idx = [{**b, **entry} if b["id"] == book_id else b for b in idx] + ([] if any(b["id"] == book_id for b in idx) else [entry])
        write_atomic(idx_path, json.dumps(idx, ensure_ascii=False, indent=1))

        tsv = LIB / "report.tsv"
        rows = {r.split("\t")[0]: r for r in (tsv.read_text(encoding="utf-8").splitlines()[1:] if tsv.exists() else [])}
        rows[book_id] = "\t".join(str(x) for x in (book_id, raw["title"], n["scanned"], n["pages"], n["lines"],
                                                   n["body_gone"], n["front"],
                                                   cov["lost"], n["flag"]))
        tsv.write_text("id\ttitle\tscanned\tpages\tlines\ttext_lines_left_out\tfront_pages_left_out"
                       "\tletters_lost_silently\tflag\n"
                       + "\n".join(rows[k] for k in sorted(rows)) + "\n", encoding="utf-8")
    print(f"{raw['title']}: {n['pages']} pages, {n['lines']} lines, {n['gone']} left out"
          + (f"  CHECK: {n['flag']}" if n["flag"] else ""))


if __name__ == "__main__":
    run_all(ids(sys.argv[1:]))
