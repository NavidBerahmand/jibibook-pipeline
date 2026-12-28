"""Each finished book as one Markdown file: chapters as headings, one paragraph a line, footnotes as [^n].
Written to jobs/<job>/out/<id>.md. Run after tidy.py.
usage: export.py [ID ...]
"""
import json
import re
import sys
from html import unescape

from job import JOB, LIB, ids

from epub import chapters

NOTE = re.compile(r'<a class="fn"[^>]*id="r(\d+)"[^>]*>.*?</a>')


def markdown(book: dict) -> str:
    out, base = [f"# {book['title']}", book["author"]], 0
    note = book.get("imprint", {}).get("note")
    if note:
        out.append(note)
    for ch in chapters(book):
        # The contents entry can say more than the heading printed on the page, so it is the one kept above it.
        if ch["title"]:
            out.append(f"## {ch['title']}")
        for i, (cls, bits, _, _) in enumerate(ch["paras"]):
            text = unescape(NOTE.sub(lambda m: f"[^{base + int(m[1])}]", "".join(bits)))
            if i == 0 and cls == "h" and text.rstrip(" :.") == (ch["title"] or "").rstrip(" :."):
                continue
            # A line of the book may open with a sign Markdown reads as its own.
            text = re.sub(r"^([#>+*-]|[0-9]+[.)])(?=\s|$)", r"\\\1", text) if text != "***" else text
            out.append(f"### {text}" if cls == "h" else f"**{text}**" if cls == "who" else text)
        out += [f"[^{base + n}]: {t}" for n, (_, t) in enumerate(ch["notes"], 1)]
        base += len(ch["notes"])
    return "\n\n".join(out) + "\n"


if __name__ == "__main__":
    (JOB / "out").mkdir(exist_ok=True)
    for b in ids(sys.argv[1:]):
        book = json.loads((LIB / b / "text.json").read_text(encoding="utf-8"))
        (JOB / "out" / f"{b}.md").write_text(markdown(book), encoding="utf-8")
        print(b)
