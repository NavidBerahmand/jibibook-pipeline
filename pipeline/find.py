"""List everything Naskban has by the job's author, from its people pages (they find what a title search misses).

People are looked up by the spellings in job.json "people"; "titles" are searched too, for books filed under no author.
Prints one line per book and writes found.json, which fetch.py reads. Publisher and year there are Naskban's own and
were wrong more than once: trust the scan's own title page.
"""
import json
import urllib.parse
import urllib.request

from job import AUTHOR, CONF, JOB

API = "https://api.naskban.ir/api/pdf/"


def get(url: str):
    r = urllib.request.urlopen(urllib.request.Request(API + url, headers={"User-Agent": "Mozilla/5.0"}), timeout=80)
    return json.load(r), json.loads(r.headers.get("paging-headers") or "{}")


def norm(s: str) -> str:
    s = (s or "").replace("ي", "ی").replace("ك", "ک").replace("آ", "ا").replace("\u200c", " ").replace("ٔ", "")
    return " ".join(s.split())


def show(how: str, b: dict) -> None:
    print(how, b["id"], b["title"], b["authorsLine"], b["translatorsLine"], b["publisherLine"], b["publishingDate"],
          b["pageCount"], sep=" | ")


people, found = {}, {}
for q in CONF.get("people", [AUTHOR]):
    for p in get("authors?PageNumber=1&PageSize=50&authorName=" + urllib.parse.quote(q))[0]:
        people[p["id"]] = p.get("name")
print("people:", people)
for i, name in people.items():
    n = 1
    while True:
        books, paging = get(f"pdfbook/by/contributer/{i}?PageNumber={n}&PageSize=21")
        for b in books:
            if b["id"] not in found:
                found[b["id"]] = b
                show(name, b)
        if not paging.get("hasNextPage"):
            break
        n += 1
for t in CONF.get("titles", []):
    query = urllib.parse.urlencode(dict(term=t, PageNumber=1, PageSize=100))
    try:
        books = get("search?" + query)[0]
    except OSError as e:
        print("search failed:", t, e)
        continue
    for b in books:
        if norm(t) in norm(b["title"]) and b["id"] not in found:
            found[b["id"]] = b
            show(f"title «{t}»", b)
(JOB / "found.json").write_text(json.dumps(list(found.values()), ensure_ascii=False), encoding="utf-8")
print(len(found), "books")
