"""Download the PDFs of the books that have a Naskban number in job.json. A PDF already in pdf/ is left alone.
usage: fetch.py [ID ...]"""
import sys
import urllib.parse
import urllib.request

from job import BOOKS, JOB, PDF, ids, load

found = {b["id"]: b for b in load(JOB / "found.json", [])}
PDF.mkdir(exist_ok=True)
for book in ids(sys.argv[1:]):
    out, n = PDF / f"{book}.pdf", BOOKS[book].get("naskban")
    if out.exists():
        print(book, "already here")
        continue
    if not n:
        print(book, "has no Naskban number: put the PDF at", out)
        continue
    if n not in found:
        sys.exit(f"{book}: {n} is not in found.json, run find.py first")
    u = urllib.parse.urlsplit(found[n]["externalPDFFileUrl"])
    req = urllib.request.Request(f"{u.scheme}://{u.netloc}{urllib.parse.quote(u.path)}", headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=100) as r:
        data = r.read()
        size = r.headers.get("content-length")
    if b"%PDF" not in data[:1024] or (size and len(data) != int(size)):
        sys.exit(f"{book}: the download is not a whole PDF")
    out.write_bytes(data)
    print(book, round(len(data) / 1e6, 1), "MB")
