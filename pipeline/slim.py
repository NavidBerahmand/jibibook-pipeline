"""The finished text of a book: library/<id>/text.json, made from book.json with everything about the scan left out.

A line is its words joined by spaces. One with more to say is [text, flags, {"ch", "mk", "n"}]: the contents entry, the
heading to show over it, and the footnotes by word number. Word order and count are book.json's own, since readers'
places, marks and highlights are kept by word number.
"""

def slim(book: dict) -> dict:
    pages = []
    for p in book["pages"]:
        lines = []
        for l in p["lines"]:
            words = [w[0] for w in l["words"]]
            if any(not w or w.split() != [w] for w in words):
                raise SystemExit(f"{book['id']} p{p['n']}: a word with a space in it: {words}")
            more = {k: l[k] for k in ("ch", "mk") if l.get(k) is not None}
            notes = {str(i): w[3] for i, w in enumerate(l["words"]) if len(w) > 3 and w[3]}
            if notes:
                more["n"] = notes
            text, f = " ".join(words), l.get("f", "")
            lines.append([text, f, more] if more else [text, f] if f else text)
        page = {"n": p["n"], "lines": lines}
        if p.get("notes"):
            page["notes"] = p["notes"]
        pages.append(page)
    head = {k: book[k] for k in ("id", "title", "author")}
    note = book.get("imprint", {}).get("note")
    if note:
        head["imprint"] = {"note": note}  # the work's own subtitle; the site says nothing of the printed edition
    return {**head, "pages": pages}
