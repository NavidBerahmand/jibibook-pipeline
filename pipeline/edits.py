"""What is set by hand for each book, kept in the job's front.json; tidy.py applies it on every rebuild.

Per book:
  imprint   {"note": the work's own subtitle}; the site says nothing of the printed edition, so nothing else is published
  drop      printed pages left out: lists of the publisher's other books, imprints, printed contents, indexes
  cut       [page, text]: a line on that page starting with text, left out (running heads the OCR kept)
  para      [page, text, k]: the k lines from that one are one paragraph (an epigraph set line by line)
  list      pages of a play's cast: every line is a paragraph of its own
  lines     pages of a play the author set line by line: each printed line stands alone; a direction in brackets runs on
  heads     [page, text]: a heading inside a chapter's opening page, under its epigraph; the chapter itself opens "at" the epigraph
  scene     true: a line opening with a number and a dash («۱۲ — حیاط، روز.») heads a scene of a screenplay
  solo      the speakers of a play or screenplay: a line holding just one of these names stands alone, set as a name
  apart     true: the names stand on lines of their own already and a direction may open with one of them (a screenplay): no
            name is parted from the words after it
  run       [k, [pages]]: a line of k letters or more that ends without a closing mark runs on into the next line, unless
            that one is a name, a heading, a direction or a dash; the pages of verse are left alone
  flow      {"kind": "prose" or "verse", "inline": [names]}: a book whose lines are set in from the edge without a paragraph
            opening there; a paragraph opens only after a line that closed one, at a direction or at a name of inline («زن:»),
            and in verse a line that stops though the next word had room stands alone
  dash      true: a line opening with a dash after a finished sentence opens a paragraph, whatever the print's indent
  mark      the heading a chapter without one gets: "num" (Persian numerals) or a literal such as "***"
  chapters  where each chapter opens; the reader starts each on a new page, a third of the way down
            {"p": n}                        the page's first line; heading from mark
            {"p": n, "head": "..."}         the page's first line; this heading
            {"p": n, "t": "...", "k": 2}    the k lines from the one starting with t are the heading ("head" above it)
            "fix" replaces the heading's misread words (a list: line by line); "title" is the contents entry if not the heading;
            {"p": n, "at": "...", "title": "..."}  opens at that line, which is no heading ("head" shows one over it)
            "plain" opens the chapter with no heading at all

In book.json a heading line carries "h" in its flags, a speaker's name "n", a chapter's first line carries "ch" (its contents entry)
and, for a heading that isn't on the page, "mk" (the heading to show).
"""
import re

SCENE = re.compile(r"[۰-۹]{1,3}\s*[—–ـ.-]\s*\S")
FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def pages_of(spec: list) -> set[int]:
    out = set()
    for s in spec:
        a, _, b = str(s).partition("-")
        out.update(range(int(a), int(b or a) + 1))
    return out


def named(ed: dict) -> set[int]:
    """The pages set by hand: a cast list or a chapter's title page is no front matter."""
    return {*ed.get("list", []), *(x[0] for x in ed.get("para", [])), *(c["p"] for c in ed.get("chapters", []))}


def text(line: dict) -> str:
    return " ".join(w[0] for w in line["words"])


def relabel(line: dict, new: str) -> None:
    """A misread heading gets its right words, spread over the line's width so the scan still lines up."""
    x0, x1 = min(w[1] for w in line["words"]), max(w[2] for w in line["words"])
    parts = new.split()
    step = (x1 - x0) / len(parts)
    # Right to left: the first word sits at the right edge.
    line["words"] = [[t, round(x1 - (i + 1) * step), round(x1 - i * step)] for i, t in enumerate(parts)]


def part_names(page: dict, names: set[str], heads: tuple = ()) -> None:
    """A speaker's name the OCR ran together with the speech goes on a line of its own. The name stands in a column to
    the right of the speeches, which tells it from a stage direction that opens with the same word."""
    lead = lambda l: next((n for n in sorted(names, key=len, reverse=True) if text(l).startswith(n + " ")), None)
    plain = sorted(l["words"][0][2] for l in page["lines"] if text(l) not in names and not lead(l))
    out, right = [], plain[len(plain) // 2] if plain else 0
    for l in page["lines"]:
        # A stage direction set across both columns comes in two pieces: they are one line.
        if out and out[-1]["words"][-1][1] > right - 10 and out[-1].get("f") != "h" and text(out[-1]).rstrip(" :") not in names \
                and text(l).rstrip(" :") not in names and right and l["words"][0][2] <= out[-1]["words"][-1][1] + 40 and len(out[-1]["words"]) < 5 and not lead(out[-1]) \
                and not (heads and text(out[-1]).startswith(heads)):
            a = out.pop()
            l = l | {"words": a["words"] + l["words"], "f": ("s" if "s" in a.get("f", "") else "") + ("e" if "e" in l.get("f", "") else "")}
        n = lead(l) if text(l).rstrip(" :") not in names else None
        k = len(n.split()) if n else 0
        called = out and text(out[-1]).rstrip(" :") in names  # «هادی جون!» under the speaker's own name calls someone
        if not n or not plain or l["words"][0][2] - right <= 60 or called:
            out.append(l)
        elif l["words"][k][0] == "و":  # «هادی و فتاح»
            out.append(l | {"f": "sen"})
        else:
            out += [dict(l, words=l["words"][:k], f="sen"), dict(l, words=l["words"][k:], f="s" + l.get("f", "").strip("sch"))]
    page["lines"] = out


def columns(pages: list[dict], skip: set[int]) -> None:
    """Paragraphs of a screenplay: speeches stand in a narrow column, directions run the full width, so an indent is told
    from the line above and not from the page. A line runs on when it stands under one that is full and in the same column."""
    wide = lambda l: l["words"][0][2] - l["words"][-1][1]
    ends = ".!؟:]»…؛—"
    last = after = None  # the line above, and whether a name stands over it
    for p in pages:
        own = [l for l in p["lines"] if len(l["words"]) > 3]
        if p["n"] in skip or not own:
            last = after = None
            continue
        each = sorted(wide(l) / len(text(l)) for l in own)[len(own) // 2]
        speech = [wide(l) for a, l in zip(p["lines"], p["lines"][1:]) if "n" in a.get("f", "") and len(l["words"]) > 3]
        top = True
        for l in p["lines"]:
            f, x = l.get("f", ""), l["words"][0][2]
            under = bool(last) and "n" in last.get("f", "")
            if not set("nhc") & set(f):
                if under and speech and wide(l) < .7 * each * len(text(l)):  # a speech given the box of the name beside it
                    f = f.replace("e", "") + ("e" if each * len(text(l)) < .8 * max(speech) else "")
                if last and not set("nhce") & set(last.get("f", "")):
                    step = 0 if top else x - last["words"][0][2]
                    if abs(step) <= .02 * p["w"] or after and step < 0 or text(last)[-1] not in ends:
                        f = f.replace("s", "")
                    elif step > 0 and "s" not in f:
                        f = "s" + f
                l["f"] = f
                if not f:
                    del l["f"]
            last, after, top = l, under, False


def flow(pages: list[dict], kind: str, inline: list[str]) -> None:
    """Paragraphs of a play whose lines are set in here and there: told from how the line above ended."""
    closed = re.compile(r"[.!؟?:;؛…»\])—–،ـ-]$")
    says = re.compile(r"(%s)( ?[\[(][^\])]*[\])])? ?:" % "|".join(map(re.escape, inline))) if inline else None
    wide = lambda l: l["words"][0][2] - l["words"][-1][1]
    skip = lambda l: "n" in l.get("f", "") or "h" in l.get("f", "") or l.get("f") == "c"
    real = lambda p, l: wide(l) < .86 * p["w"] or len(l["words"]) > 9
    lines, per = [(p, l) for p in pages for l in p["lines"]], {}
    for p, l in lines:
        if not skip(l) and len(text(l)) > 25 and real(p, l):
            per.setdefault(p["n"], []).append(wide(l) / len(text(l)))
    every = sorted(c for v in per.values() for c in v)
    letter = {n: sorted(v)[len(v) // 2] for n, v in per.items() if len(v) > 5}  # how wide a letter is on that page

    def size(p, l):
        n = len(text(l))
        return max(min(wide(l) / letter.get(p["n"], every[len(every) // 2]), n * 1.25), n * .95) if real(p, l) else n
    sizes = sorted(size(p, l) for p, l in lines if not skip(l) and not text(l).startswith("["))
    full, shut, inside = sizes[int(len(sizes) * .97)], True, False
    for k, (p, l) in enumerate(lines):
        f, t, after = l.get("f", ""), text(l), lines[k + 1][1] if k + 1 < len(lines) else None
        if skip(l):
            shut, inside = True, False
            continue
        s = shut and "s" in f or bool(says and says.match(t)) or t[0] in "[(" and "s" in f and not inside
        if s and not shut and k and not skip(lines[k - 1][1]):
            lines[k - 1][1]["f"] = lines[k - 1][1].get("f", "").replace("e", "") + "e"
        inside = (inside or t[0] in "[(" and s) and not re.search(r"[\])]", t)
        e = "e" in f and not (kind == "prose" and not closed.search(t) and after and not skip(after))
        if kind == "verse" and after and not inside and not skip(after):
            e = t[-1] == "]" and t[0] == "[" or not text(after).startswith("را ") and full - size(p, l) > len(text(after).split()[0]) + 3
        l["f"] = ("s" if s else "") + ("e" if e else "")
        if not l["f"]:
            del l["f"]
        shut = e


def apply(book: dict, ed: dict) -> dict:
    if not ed:
        return book
    drop = pages_of(ed.get("drop", []))
    book["pages"] = [p for p in book["pages"] if p["n"] not in drop]
    by_n = {p["n"]: p for p in book["pages"]}
    for n, t in ed.get("cut", []):
        p = by_n[n]
        hit = next((l for l in p["lines"] if text(l).startswith(t)), None)
        if hit is None:
            raise SystemExit(f"{book['id']}: no line on p{n} starts with {t!r}")
        p["lines"].remove(hit)
    find = lambda n, t: next((i for i, l in enumerate(by_n[n]["lines"]) if text(l).startswith(t)), None)
    for n in ed.get("list", []):
        whole = True
        for l in by_n[n]["lines"]:
            opens, whole = whole, text(l).count("(") <= text(l).count(")") if whole else ")" in text(l)
            l["f"] = ("s" if opens else "") + ("e" if whole else "")
            if not l["f"]:
                del l["f"]
    for n, t, k in ed.get("para", []):
        i = find(n, t)
        if i is None:
            raise SystemExit(f"{book['id']}: no line on p{n} starts with {t!r}")
        for j, l in enumerate(by_n[n]["lines"][i:i + k]):
            l["f"] = ("s" if j == 0 else "") + ("e" if j == k - 1 else "")
            if not l["f"]:
                del l["f"]
    inside = False
    for p in [p for p in book["pages"] if p["n"] in pages_of(ed.get("lines", []))]:
        for l in p["lines"]:
            if "[" in text(l) or "]" in text(l):
                inside = text(l).rfind("[") > text(l).rfind("]")
            if l.get("f") not in ("h", "c"):
                l["f"] = l.get("f", "").replace("e", "") + ("" if inside else "e")
                if not l["f"]:
                    del l["f"]
    for n, t in ed.get("heads", []):  # a scene's heading may come twice on a page: listed twice, the next one is taken
        i = next((i for i, l in enumerate(by_n[n]["lines"]) if text(l).startswith(t) and l.get("f") != "h"), None)
        if i is None:
            raise SystemExit(f"{book['id']}: no line on p{n} starts with {t!r}")
        by_n[n]["lines"][i]["f"] = "h"
    for p in book["pages"] if ed.get("scene") else []:
        for l, after in zip(p["lines"], [*p["lines"][1:], None]):
            if SCENE.match(text(l)):
                l["f"] = "h"
                if after and text(l)[-1] not in ".:؟!" and text(after).endswith(".") and len(text(after)) < 30:
                    after["f"] = "h"
    names, prev = set(ed.get("solo", [])), None
    for p in book["pages"] if names and not ed.get("apart") else []:
        if p["n"] not in ed.get("list", []):
            part_names(p, names, tuple(c["t"] for c in ed.get("chapters", []) if "t" in c and c["p"] == p["n"]))
    for p in book["pages"] if names or ed.get("dash") else []:
        for l in p["lines"]:
            t, f = text(l), l.get("f", "")
            if t.rstrip(" :") in names and f != "h" and not (ed.get("apart") and p["n"] in ed.get("list", [])):
                l["f"] = "sen"  # n: a speaker's name, set apart from the speech under it
            elif names and f == "c" and not re.fullmatch(r"[۰-۹]{1,2}|\*\*\*|(پرده|پایان)\W*", t):
                l["f"] = "se"  # a short stage direction in the middle of the measure is no heading
            elif ed.get("dash") and t.startswith("—") and prev and prev[-1] in ".:!?؟»…" and "s" not in f:
                l["f"] = "s" + f
            prev = t
    if ed.get("apart"):
        columns(book["pages"], set(pages_of(ed.get("list", []))))
    inside, prev = False, {}  # a stage direction runs on until its bracket closes, however its narrow lines are set
    for p in book["pages"] if names else []:
        for l in p["lines"] if p["n"] not in ed.get("list", []) else []:
            f = l.get("f", "")
            if "n" in f or "h" in f:
                inside = False
            elif inside and "s" in f and "e" not in prev.get("f", ""):
                l["f"] = f.replace("s", "")
            inside, prev = (inside or "[" in text(l)) and text(l).rfind("]") <= text(l).rfind("["), l
    if "flow" in ed:
        flow([p for p in book["pages"] if p["n"] not in pages_of(ed.get("list", []))], ed["flow"]["kind"], ed["flow"].get("inline", []))
    if "run" in ed:
        lines = [l for p in book["pages"] if p["n"] not in ed["run"][1] for l in p["lines"]]
        for l, after in zip(lines, lines[1:]):
            f, g, t = l.get("f", ""), after.get("f", ""), text(l)
            if set(f + g) & set("nhc") or len(t) < ed["run"][0] or re.search(r"[.!؟?:;؛…»\])—–،ـ-]$", t) or text(after)[0] in "[(—–":
                continue
            for x, k in ((l, "e"), (after, "s")):
                if k in x.get("f", ""):
                    x["f"] = x["f"].replace(k, "")
                    if not x["f"]:
                        del x["f"]
    mark, count = ed.get("mark"), 0
    for c in ed.get("chapters", []):
        p = by_n.get(c["p"])
        if not p or not p["lines"]:
            raise SystemExit(f"{book['id']}: chapter page p{c['p']} is not in the book")
        if "at" in c:  # the page shows no heading: the chapter's name goes on the line it opens with
            hit = next((l for l in p["lines"] if text(l).startswith(c["at"])), None)
            if hit is None:
                raise SystemExit(f"{book['id']}: no line on p{c['p']} starts with {c['at']!r}")
            hit["ch"] = c["title"]
            if "head" in c:  # shown over that line, below whatever the page opens with (an epigraph)
                hit["mk"] = c["head"]
            continue
        if "t" in c:
            i = next((i for i, l in enumerate(p["lines"]) if text(l).startswith(c["t"])), None)
            if i is None:
                raise SystemExit(f"{book['id']}: no line on p{c['p']} starts with {c['t']!r}")
            heads = p["lines"][i:i + c.get("k", 1)]
            if isinstance(c.get("fix"), list):
                for l, t in zip(heads, c["fix"]):
                    relabel(l, t)
            elif "fix" in c:
                relabel(heads[0], c["fix"])
                for extra in heads[1:]:
                    p["lines"].remove(extra)
                heads = heads[:1]
            for l in heads:
                l["f"] = "h"
            title = ": ".join(text(l) for l in heads)
            # A heading that is only a number is listed with the chapter's opening words, as one without a heading is.
            rest = p["lines"][p["lines"].index(heads[-1]) + 1:]
            if title.strip().isdigit() and rest:
                title = f"{title}. {' '.join(text(rest[0]).split()[:6])}…"
            heads[0]["ch"] = c.get("title") or (f"{c['head']}: {title}" if "head" in c else title)
            if "head" in c:  # a chapter number the OCR left out, shown over the heading it has
                heads[0]["mk"] = c["head"]
            continue
        first = p["lines"][0]
        count += 1
        if "head" in c:
            first["mk"] = c["head"]
        elif not c.get("plain") and mark:
            first["mk"] = str(count).translate(FA) if mark == "num" else mark
        title = c.get("title") or c.get("head")
        if not title:
            # A chapter with no name is listed by its opening words.
            words = text(first).split()[:6]
            title = " ".join(words) + "…"
            if mark == "num":
                title = f"{str(count).translate(FA)}. {title}"
        first["ch"] = title
    if "imprint" in ed:
        book["imprint"] = ed["imprint"]
    return book
