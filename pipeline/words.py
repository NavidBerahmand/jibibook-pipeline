"""Word counts of the finished books: the yardstick for a word that looks misread."""
import collections
import json
import re

from job import BOOKS, SITE

MARKS = re.compile("[\u064b-\u0655]")


def plain(s: str) -> list[str]:
    """The words of a text, letters only, a compound's parts apart."""
    return re.findall(r"[^\W\d_]+", MARKS.sub("", s).replace("\u200c", " "))


def corpus() -> collections.Counter:
    C, files = collections.Counter(), [f for f in SITE.glob("library/*/text.json") if f.parent.name not in BOOKS]
    if not files:
        raise SystemExit(f"no books under {SITE}/library: set JIBIBOOK_TEXTS to a clone of jibibook-texts")
    for f in files:
        for p in json.loads(f.read_text(encoding="utf-8"))["pages"]:
            for l in p["lines"]:
                C.update(plain(l if isinstance(l, str) else l[0]))
    return C
