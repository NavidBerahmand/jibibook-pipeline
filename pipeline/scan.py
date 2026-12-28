"""PDF pages to page images: library/<id>/pages/pNNN.webp, and a raw.json that lists them with no text yet.
usage: scan.py [ID ...]"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor

import pypdfium2 as pdfium
from PIL import Image

from bilevel import save_cover, save_page
from job import AUTHOR, BOOKS, LIB, PDF, ids


def sharpness(page) -> float:
    """Pixels per point of the scan inside the page: small sheets often hold a finer image than 200 dpi."""
    best = 0.0
    for o in page.get_objects(max_depth=2):
        if o.type == pdfium.raw.FPDF_PAGEOBJ_IMAGE:
            left, _, right, _ = o.get_bounds() if hasattr(o, "get_bounds") else o.get_pos()
            best = max(best, o.get_px_size()[0] / max(1, right - left)) if right - left > page.get_width() / 2 else best
    return best


def scan(job):
    book, n, spread = job
    page = pdfium.PdfDocument(PDF / f"{book}.pdf")[n - 1]
    wide = page.get_width() > page.get_height()
    fine = min(sharpness(page), (3000 if spread and wide else 1500) / page.get_width())  # 1500 px a book page is plenty
    if not (spread and wide):  # a cover or a last page may stand alone in a book of spreads
        img = page.render(scale=max(200 / 72, fine)).to_pil().convert("RGB")
        parts = [(2 * n - 1 if spread else n, img)]
    elif fine > 2.5:
        img = page.render(scale=fine).to_pil().convert("RGB")
        w = img.width // 2
        parts = [(2 * n - 1, img.crop((w, 0, img.width, img.height))), (2 * n, img.crop((0, 0, w, img.height)))]
    else:  # two book pages on one sheet, the right-hand one first; tiny images, so enlarged smoothly
        img = page.render(scale=1).to_pil().convert("RGB")
        img = img.resize((img.width * 5 // 2, img.height * 5 // 2), Image.LANCZOS)
        w = img.width // 2
        parts = [(2 * n - 1, img.crop((w, 0, img.width, img.height))), (2 * n, img.crop((0, 0, w, img.height)))]
    rows = []
    for k, part in parts:
        name = f"pages/p{k:03d}.webp"
        save_page(part, LIB / book / name)
        rows.append(dict(n=k, img=name, w=part.width, h=part.height, lines=[]))
    return rows


if __name__ == "__main__":
    with ProcessPoolExecutor(8) as pool:
        for b in ids(sys.argv[1:]):
            conf, d = BOOKS[b], LIB / b
            cover = conf.get("cover", 0)
            if (d / "raw-ocr.json").exists():
                sys.exit(f"{b} has been read already; move {d} away to start it over")
            (d / "pages").mkdir(parents=True, exist_ok=True)
            doc = pdfium.PdfDocument(PDF / f"{b}.pdf")
            if cover:
                save_cover(doc[cover - 1].render(scale=110 / 72).to_pil(), d / "cover.jpg")
            jobs = [(b, n, conf.get("spread", False)) for n in range(1, len(doc) + 1) if n != cover]
            pages = [r for rows in pool.map(scan, jobs, chunksize=4) for r in rows]
            raw = dict(id=b, title=conf["title"], author=conf.get("author", AUTHOR), pages=pages)
            (d / "raw.json").write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
            print(b, len(pages), "pages", flush=True)
