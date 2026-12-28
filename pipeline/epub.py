"""An EPUB of each finished book: title page, contents, footnotes that open in place. Written to jobs/<job>/out/<id>.epub.

The cover is jobs/<job>/covers/<id>.jpg; without one the book simply has none. Run after tidy.py.
usage: epub.py [ID ...]
"""
import io
import json
import re
import sys
import uuid
import zipfile
from datetime import date
from html import escape
from pathlib import Path

from job import JOB, LIB, ROOT, ids, load

OUT = JOB / "out"
PUNCT = re.compile(r"^[.،:؛!؟)»\]]+$")
# A book with no chapters gets a place in the contents about every so many words.
STEP = 1800

CSS = """@font-face { font-family: Parastoo; src: url(fonts/Parastoo.woff2); }
@font-face { font-family: Parastoo; font-weight: bold; src: url(fonts/Parastoo-Bold.woff2); }
body { direction: rtl; font-family: Parastoo, serif; line-height: 1.95; margin: 0 4%; }
p { margin: 0 0 .5em; text-align: justify; orphans: 2; widows: 2; }
p.c, p.h { text-align: center; font-weight: bold; }
p.c { margin: 1.2em 0; }
p.who { font-weight: bold; margin-bottom: 0; break-after: avoid; page-break-after: avoid; }
p.h { break-after: avoid; page-break-after: avoid; }
h1, h2 { text-align: center; font-weight: bold; line-height: 1.6; }
h2 { font-size: 1.35em; margin: 18% 0 1.6em; break-after: avoid; page-break-after: avoid; }
.open { padding-top: 18%; }
p.end { text-align: center; font-size: .85em; opacity: .55; margin-top: 2.5em; }
a.fn { font-size: .7em; line-height: 0; vertical-align: super; text-decoration: none; padding: 0 .15em; }
aside { font-size: .88em; margin-top: 1em; }
aside p { text-align: right; }
.cover { margin: 0; padding: 0; text-align: center; }
.cover img { max-width: 100%; height: 100vh; }
.title, .about { text-align: center; }
.title p, .about p { text-align: center; }
.title h1 { font-size: 2em; margin: 28% 0 .3em; }
.title .by { font-size: 1.15em; }
.title .tr, .title .note { font-size: .95em; opacity: .75; }
.about { margin-top: 18%; }
.about .small { font-size: .88em; }
nav ol { list-style: none; padding: 0; margin: 0; }
nav li { margin: .55em 0; }
nav a { text-decoration: none; color: inherit; }
"""


def esc(s) -> str:
    return escape(str(s), quote=True)


def page(title: str, body: str, kind: str = "", cls: str = "") -> str:
    return ('<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n<html xmlns="http://www.w3.org/1999/xhtml" '
            'xmlns:epub="http://www.idpf.org/2007/ops" lang="fa" xml:lang="fa" dir="rtl">\n<head><meta charset="utf-8"/>'
            f'<title>{esc(title)}</title><link rel="stylesheet" href="style.css"/></head>\n'
            f'<body{f" class={chr(34)}{cls}{chr(34)}" if cls else ""}><section{f" epub:type={chr(34)}{kind}{chr(34)}" if kind else ""}>\n'
            f'{body}\n</section></body></html>\n')


def people(author: str) -> list[tuple[str, str]]:
    """«الف، ترجمهٔ ب» or «الف و ب» as (name, role)."""
    out = []
    for part in author.split("، "):
        role = "trl" if part.startswith("ترجمهٔ ") else "aut"
        out += [(n, role) for n in part.removeprefix("ترجمهٔ ").split(" و ")]
    return out


def chapters(book: dict) -> list[dict]:
    """The text cut into files, one a chapter: {title, paras: [(class, html, words before, first words)], notes}."""
    out = [{"title": None, "paras": [], "notes": []}]
    para, opening, count = False, False, 0
    for pg in book["pages"]:
        for raw in pg["lines"]:
            text, f, more = (raw, "", {}) if isinstance(raw, str) else (raw + [{}])[:3] if len(raw) == 2 else raw
            words, head = text.split(" "), "h" in f
            if more.get("ch"):
                if out[-1]["paras"]:
                    out.append({"title": None, "paras": [], "notes": []})
                out[-1]["title"], opening = more["ch"], True
                if more.get("mk"):
                    out[-1]["paras"].append(["h", [esc(more["mk"])], count, more["mk"]])
                    opening = para = False
            cur = out[-1]
            if not para or head or "s" in f or f == "c" or opening:
                cur["paras"].append(["h" if head else "c" if f == "c" else "who" if "n" in f else "", [], count, text])
                opening, para = False, True
            bits = cur["paras"][-1][1]
            for i, w in enumerate(words):
                bits.append(("" if not bits or PUNCT.match(w) else " ") + esc(w))
                for k in more.get("n", {}).get(str(i), []):
                    note = pg["notes"][k]
                    n = len(cur["notes"]) + 1
                    cur["notes"].append((note["m"], note["t"]))
                    bits.append(f'<a class="fn" epub:type="noteref" role="doc-noteref" id="r{n}" href="#n{n}">{esc(note["m"])}</a>')
            count += len(words)
            if head or "e" in f or f == "c":
                para = False
    return out


def body(ch: dict, last: bool, marks: set[int]) -> str:
    out, titled = [], False
    for i, (cls, bits, _, _) in enumerate(ch["paras"]):
        html = "".join(bits)
        if cls == "h" and not titled and ch["title"] and i == 0:
            out.append(f"<h2>{html}</h2>")
            titled = True
            continue
        attrs = f' id="p{i}"' if i in marks else ""
        names = " ".join(filter(None, [cls, "open" if i == 0 else ""]))
        out.append(f'<p{attrs}{f" class={chr(34)}{names}{chr(34)}" if names else ""}>{html}</p>')
    if last:
        out.append('<p class="end">پایان</p>')
    for n, (m, t) in enumerate(ch["notes"], 1):
        out.append(f'<aside epub:type="footnote" role="doc-footnote" id="n{n}"><p dir="auto"><a href="#r{n}">{esc(m)}</a> {esc(t)}</p></aside>')
    return "\n".join(out)


def build(book: dict, entry: dict, cover: bytes | None, modified: str) -> dict[str, bytes | str]:
    title, author = book["title"], book["author"]
    note = book.get("imprint", {}).get("note")
    files: dict[str, bytes | str] = {"style.css": CSS, **({"cover.jpg": cover} if cover else {})}
    for f in ("Parastoo.woff2", "Parastoo-Bold.woff2", "Parastoo-OFL.txt"):
        files[f"fonts/{f}"] = (ROOT / "fonts" / f).read_bytes()
    if cover:
        files["cover.xhtml"] = page(title, f'<img src="cover.jpg" alt="جلد کتاب {esc(title)}، {esc(author)}"/>', "cover", "cover")
    by = "".join(f'<p class="{"tr" if part.startswith("ترجمهٔ") and i else "by"}">{esc(part)}</p>' for i, part in enumerate(author.split("، ")))
    files["title.xhtml"] = page(title, f"<h1>{esc(title)}</h1>{by}" + (f'<p class="note">{esc(note)}</p>' if note else ""), "titlepage", "title")

    chs, toc = chapters(book), []
    if len(chs) == 1 and not chs[0]["title"]:
        nxt, marks = 0, set()
        for i, (_, _, k, text) in enumerate(chs[0]["paras"]):
            if k >= nxt:
                words = re.sub(r"^—\s*|[.،:؛]+$", "", " ".join(text.split(" ")[:7]))
                toc.append((f"c01.xhtml#p{i}", f"{words}…" if k else "آغاز کتاب"))
                marks.add(i)
                nxt = k + STEP
        names = [("c01.xhtml", chs[0], marks)]
    else:
        names = [(f"c{i:02d}.xhtml", c, set()) for i, c in enumerate(chs, 1)]
        toc = [(n, c["title"] or "آغاز کتاب") for n, c, _ in names]
    for n, c, marks in names:
        files[n] = page(c["title"] or title, body(c, n == names[-1][0], marks), "bodymatter" if len(names) == 1 else "chapter")
    files["about.xhtml"] = page("دربارهٔ این نسخه", """<p class="small">متن را هوش مصنوعی از روی اسکن کتاب خوانده و سپس نمونه‌خوانی کرده است. شاید هنوز چند کلمهٔ اشتباه در آن مانده باشد.</p>""", "afterword", "about")
    toc.append(("about.xhtml", "دربارهٔ این نسخه"))
    items = "".join(f'<li><a href="{h}">{esc(t)}</a></li>\n' for h, t in toc)
    cover_mark = '<li><a epub:type="cover" href="cover.xhtml">جلد</a></li>' if cover else ""
    files["nav.xhtml"] = page("فهرست", f"""<h2>فهرست</h2>
<nav epub:type="toc" role="doc-toc" aria-label="فهرست"><ol>
{items}</ol></nav>
<nav epub:type="landmarks" hidden="hidden" aria-label="راهنما"><ol>{cover_mark}<li><a epub:type="toc" href="nav.xhtml">فهرست</a></li><li><a epub:type="bodymatter" href="{names[0][0]}">متن</a></li></ol></nav>""")
    # Older readers find the contents here.
    uid = f'urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, f"{author}/{book["id"]}")}'
    points = "".join(f'<navPoint id="n{i}" playOrder="{i}"><navLabel><text>{esc(t)}</text></navLabel><content src="{h}"/></navPoint>\n' for i, (h, t) in enumerate(toc, 1))
    files["toc.ncx"] = ('<?xml version="1.0" encoding="utf-8"?>\n<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1" xml:lang="fa" dir="rtl">'
                        f'<head><meta name="dtb:uid" content="{uid}"/></head><docTitle><text>{esc(title)}</text></docTitle><navMap>\n{points}</navMap></ncx>\n')

    kinds = {".xhtml": "application/xhtml+xml", ".css": "text/css", ".jpg": "image/jpeg",
             ".woff2": "font/woff2", ".txt": "text/plain", ".ncx": "application/x-dtbncx+xml"}
    props = {"nav.xhtml": "nav", "cover.jpg": "cover-image"}
    ident = lambda n: re.sub(r"\W", "-", n)
    manifest = "\n".join(f'<item id="{ident(n)}" href="{n}" media-type="{kinds[Path(n).suffix]}"' + (f' properties="{props[n]}"' if n in props else "") + "/>" for n in files)
    spine = [*(["cover.xhtml"] if cover else []), "title.xhtml", "nav.xhtml", *(n for n, _, _ in names), "about.xhtml"]
    who = "\n".join(f'<dc:creator id="who{i}">{esc(n)}</dc:creator><meta refines="#who{i}" property="role" scheme="marc:relators">{r}</meta>' for i, (n, r) in enumerate(people(author), 1))
    files["book.opf"] = f"""<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="uid" xml:lang="fa" dir="rtl" prefix="ibooks: http://vocabulary.itunes.apple.com/rdf/ibooks/vocabulary-extensions-1.0/">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:identifier id="uid">{uid}</dc:identifier>
<dc:title>{esc(title)}</dc:title>
<dc:language>fa</dc:language>
{who}
<dc:subject>{esc(entry.get("shelf", "داستان"))}</dc:subject>
<dc:description>{esc(entry.get("blurb", ""))}</dc:description>
<meta property="dcterms:modified">{modified}</meta>
<meta property="ibooks:specified-fonts">true</meta>
{'<meta name="cover" content="cover-jpg"/>' if cover else ""}
</metadata>
<manifest>
{manifest}
</manifest>
<spine toc="toc-ncx" page-progression-direction="rtl">
{"".join(f'<itemref idref="{ident(n)}"/>' for n in spine)}
</spine>
</package>
"""
    return files


def pack(files: dict) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        def add(name, data, how=zipfile.ZIP_DEFLATED):
            info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.compress_type, info.external_attr = how, 0o644 << 16
            z.writestr(info, data, compresslevel=9)
        add("mimetype", "application/epub+zip", zipfile.ZIP_STORED)
        add("META-INF/container.xml", '<?xml version="1.0"?>\n<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
            '<rootfile full-path="OEBPS/book.opf" media-type="application/oebps-package+xml"/></rootfiles></container>\n')
        for n, d in files.items():
            add(f"OEBPS/{n}", d)
    return buf.getvalue()


def main() -> None:
    catalog = load(JOB / "catalog.json", {})
    OUT.mkdir(exist_ok=True)
    for b in ids(sys.argv[1:]):
        text = LIB / b / "text.json"
        if not text.exists():
            sys.exit(f"{b}: no text.json, run tidy.py first")
        cover, out = JOB / "covers" / f"{b}.jpg", OUT / f"{b}.epub"
        book = {**json.loads(text.read_text(encoding="utf-8")), "id": b}
        out.write_bytes(pack(build(book, catalog.get(b, {}), cover.read_bytes() if cover.exists() else None, f"{date.today()}T00:00:00Z")))
        print(b, out.stat().st_size // 1024, "KB", "" if cover.exists() else "(no cover)")


if __name__ == "__main__":
    main()
