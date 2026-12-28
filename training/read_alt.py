"""Read a second, cleaner scan of a book (same printing) with Ketab and Bina, for labels to carry over to the
damaged scan in the library. Renders the PDF at 200 dpi grayscale to alt/<id>/pages/pNNN.png and writes
alt/<id>/raw.json: per page, body lines with box, role, Ketab's text and Bina's text for the same box.
usage: HF_HOME=../.hf-ketab ../.venv-train/bin/python read_alt.py ID PDF
"""
import json, sys
from pathlib import Path

import numpy as np
import pypdfium2 as pdfium
from PIL import Image
from ketab_ocr.book import convert, load_models

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from microscopy import Microscopy  # noqa: E402


def main():
    book_id, pdf = sys.argv[1], Path(sys.argv[2])
    out = HERE / "alt" / book_id
    (out / "pages").mkdir(parents=True, exist_ok=True)
    doc = pdfium.PdfDocument(str(pdf))
    imgs = []
    for i in range(len(doc)):
        p = out / "pages" / f"p{i + 1:03d}.png"
        if not p.exists():
            doc[i].render(scale=200 / 72).to_pil().convert("L").save(p)
        imgs.append(p)
    res = convert(imgs, out / "ketab", models=load_models(), title=book_id,
                  progress=lambda i, _: print("page", i, flush=True) if i % 20 == 0 else None)
    by_name = {p.name: p for p in res.pages}
    bina, pages = Microscopy(), []
    for n, img in enumerate(imgs, 1):
        page = by_name.get(img.stem) or next(p for k, p in by_name.items() if k.endswith(img.stem))
        lines = [l for l in page.in_order() if str(l.role) == "body" and l.text.strip()]
        gray = np.asarray(Image.open(img).convert("L"))
        reads = bina.read(gray, [list(l.box) for l in lines]) if lines else []
        pages.append(dict(n=n, img=f"pages/{img.name}", lines=[
            dict(box=[int(v) for v in l.box], ketab=l.text, bina=b) for l, (b, _) in zip(lines, reads)]))
    (out / "raw.json").write_text(json.dumps(dict(id=book_id, pages=pages), ensure_ascii=False))
    print(sum(len(p["lines"]) for p in pages), "body lines")


main()
