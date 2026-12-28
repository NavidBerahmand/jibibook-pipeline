"""Collect the proofreader's proof/*/answer.json into answers/<id>.json, which tidy.py reads.

usage: apply.py            only check: problems, and what changed, into proof/changes.tsv and proof/doubts.tsv
       apply.py --moved    also show the pages whose line numbers had to be matched again
       apply.py --write    write answers/, with fixes.json laid over them

fixes.json holds corrections checked by eye on the scan: {"book": {"page": {"i": "the whole line"}}}. A null drops the
line, and "+i" adds a line (or a list of lines) after line i, "+-1" at the top of the page. A text given for a line the
OCR took for a running head («header») also puts that line back into the body: suspects of this kind come from heads.py.
"""
import collections
import json
import re
import sys

from batches import SKIP_ROLES
from job import ANSWERS, BOOKS, JOB, LIB, PROOF, load
from realign import LET, SIM, realign

idx = load(PROOF / "index.json", {})
SKIP = {(b, str(p)) for b, c in BOOKS.items() for p in c.get("skip_proof", [])}
books, bad, doubts, changes = collections.defaultdict(dict), [], [], []
raws, moved, kept = {}, [], []


for k, (b, pages) in idx.items():
    f = PROOF / k / "answer.json"
    if not f.exists():
        bad.append((k, "no answer")); continue
    try:
        a = json.loads(f.read_text())
    except Exception as e:
        bad.append((k, f"json {e}")); continue
    a = {re.sub(r"\D", "", p).lstrip("0"): v for p, v in a.items()}
    if set(a) != {str(p) for p in pages}:
        bad.append((k, f"pages {sorted(a)} not {pages}"))
    raw = raws.setdefault(b, {p["n"]: p for p in json.loads((LIB / b / "raw.json").read_text())["pages"]})
    for p, v in a.items():
        if (b, p) in SKIP: continue
        L = raw[int(p)]["lines"]
        lines, lost = [], []
        ans = {int(re.sub(r"\D", "", str(i))): t for i, t in (v.get("lines") or {}).items()}
        raw_t = lambda i: " ".join(w[0] for w in L[i]["words"])
        # A line the OCR ran together with its speaker's name, given back as the name alone or the speech alone, is in its place.
        part = lambda i, t: SIM(raw_t(i)[:len(t)], t) >= .6 or SIM(raw_t(i)[-len(t):], t) >= .6
        if any(i >= len(L) or (len(LET(t)) > 3 and SIM(raw_t(i), t) < .5 and not part(i, t)) for i, t in ans.items()):
            # Either the numbering slipped, or the proofreader set lines the OCR had swapped in their right order. Taken as
            # numbered, a slip doubles some words and loses others; a swap keeps the page's words.
            whole = [raw_t(i) for i in range(len(L))]
            back, lost = realign(whole, ans)
            bag = lambda ts: collections.Counter(LET(w) for t in ts for w in t.split())
            extra = [m.get("text", "") for m in v.get("missing") or []]
            off = lambda a, more: sum(((x := bag([a.get(i, t) for i, t in enumerate(whole)] + extra + more)) - bag(whole)).values()) + sum((bag(whole) - x).values())
            if all(i < len(L) for i in ans) and off(ans, []) <= off(back, [t for _, t in lost]):
                lost = []
                kept.append((b, p))
            else:
                ans = back
                moved.append((k, b, p, ans, lost, v.get("missing"), v.get("drop")))
        for i, t in ans.items():
            old = " ".join(w[0] for w in L[i]["words"])
            t = " ".join(t.split())
            if not t: bad.append((k, f"p{p} line {i} emptied: {old}")); continue
            lines.append({"i": i, "text": t})
            if LET(old) != LET(t): changes.append((b, int(p), i, old, t))
        miss = [{"after": int(m["after"]), "text": m["text"]} for m in v.get("missing") or [] if m.get("text", "").strip()]
        miss += [{"after": i, "text": t} for i, t in lost]
        # A line given as missing that the page already has: the proofreader's numbering slipped there, nothing is lost.
        # Not so when the same answer drops that line, which moves it, or for a short line such as a speaker's name, which
        # a page has many times: that one counts only when it stands right there.
        fixed, gone = {l["i"]: l["text"] for l in lines}, {int(i) for i in v.get("drop") or []}
        have = {i: {LET(raw_t(i)), LET(fixed.get(i, ""))} for i in range(len(L)) if i not in gone}
        near = lambda m: range(m["after"] - 1, m["after"] + 2) if len(LET(m["text"])) < 16 else have
        twice = lambda m: len(LET(m["text"])) > 3 and any(LET(m["text"]) in have.get(i, ()) for i in near(m))
        miss = [m for m in miss if not twice(m)]
        for m in miss: changes.append((b, int(p), m["after"], "+", m["text"]))
        drop = [int(i) for i in v.get("drop") or []]
        for i in drop:
            if i < len(L) and L[i]["role"] not in ("header", "pagenum"): changes.append((b, int(p), i, " ".join(w[0] for w in L[i]["words"]), "-"))
        for d in v.get("doubts") or []: doubts.append((b, int(p), d.get("i"), d.get("kind"), d.get("note")))
        books[b][p] = {"answer": {"lines": lines, "missing": miss, "drop": drop, "doubts": v.get("doubts") or []}}
# Lines a typed copy confirmed (witness.py) never went to the proofreader; their spacing follows the lines that did.
for b, ps in books.items():
    settled = load(PROOF / f"settled-{b}.json", {})
    if not settled: continue
    from witness import habits, site_texts, space
    own, others = habits(l["text"] for v in ps.values() for l in v["answer"]["lines"]), habits(site_texts())
    for p, done in settled.items():
        if p not in ps: continue  # its folder has no answer yet
        a = ps[p]["answer"]; have = {l["i"] for l in a["lines"]} | set(a["drop"])
        a["lines"] += [{"i": int(i), "text": space(t, own, others)} for i, t in done.items() if int(i) not in have]
(PROOF / "changes.tsv").write_text("\n".join("\t".join(map(str, c)) for c in changes))
(PROOF / "doubts.tsv").write_text("\n".join("\t".join(map(str, d)) for d in doubts))
print(len(bad), "problems"); [print(" ", *x) for x in bad[:20]]
print({b: len(v) for b, v in books.items()}, len(changes), "letter changes", collections.Counter(d[3] for d in doubts))
print(len(moved), "pages renumbered;", len(kept), "taken as numbered:", " ".join(f"{b}:{p}" for b, p in kept))
if "--moved" in sys.argv:
    for k, b, p, ans, lost, miss, drop in moved:
        print("##", k, b, p, "lost", lost, "missing", miss, "drop", drop)
if "--write" in sys.argv:
    for b, ps in load(JOB / "fixes.json", {}).items():
        for p, ls in ps.items():
            a = books[b].setdefault(p, {"answer": {"lines": [], "missing": [], "drop": [], "doubts": []}})["answer"]
            for i, t in ls.items():
                if i.startswith("+"): a["missing"] = [m for m in a["missing"] if m["after"] != int(i[1:])] + [{"after": int(i[1:]), "text": x} for x in ([t] if isinstance(t, str) else t)]; continue
                a["lines"] = [l for l in a["lines"] if l["i"] != int(i)]
                a["drop"] = [d for d in a["drop"] if d != int(i)]
                if t is None: a["drop"].append(int(i))
                else:
                    a["lines"].append({"i": int(i), "text": t})
                    if raws[b][int(p)]["lines"][int(i)]["role"] in SKIP_ROLES: a.setdefault("keep", []).append(int(i))
    # Spacing and digits the proofreader left as printed, and what job.json asks for in this book.
    for b, ps in books.items():
        for p, v in ps.items():
            a = v["answer"]; have = {l["i"]: l for l in a["lines"]}
            for i, l in enumerate(raws[b][int(p)]["lines"]):
                t = have[i]["text"] if i in have else " ".join(w[0] for w in l["words"])
                if t is None: continue
                u = re.sub(r"(?<![\w\u200c])(ن?می) (?!که|بزنیم)(?=\w)", "\\1\u200c", t)
                for wrong, right in BOOKS[b].get("replace", {}).items(): u = u.replace(wrong, right)
                words = BOOKS[b].get("words", {})
                if words: u = re.sub(r"[\w\u200c\u0654\u064b]+", lambda m: words.get(m[0], m[0]), u)
                if not re.search("[A-Za-z]", u): u = u.translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))
                if BOOKS[b].get("hamza"): u = re.sub(r"[هة]\u200c?ء(?!\w)", "هٔ", u)
                if u != t:
                    if i in have: have[i]["text"] = u
                    else: a["lines"].append({"i": i, "text": u})
    ANSWERS.mkdir(exist_ok=True)
    for b, ps in books.items():
        (ANSWERS / f"{b}.json").write_text(json.dumps({"model": "claude-sonnet-5-6", "pages": ps}, ensure_ascii=False))
    print("written")
