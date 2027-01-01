"""Read a book's page images with Ketab OCR (pip ketab-ocr) and our own line reader, model/ft5.onnx.

Ketab finds the layout and the lines; ft5 is its reader (v11) fine-tuned on damaged letterpress and on the Hedayat
books' corrected lines (training/). Each line keeps Ketab's role (body, heading, footnote, header, pagenum, ...) so tidy.py
can leave out running heads and folios by role; word boxes come from the reader's own letter positions
(ketab_words.py). Writes raw.json, and raw-ocr.json, the same reading kept as it was before stops.py and the like.

usage: read.py [ID ...]      KETAB_READER=stock reads with Ketab's own reader, KETAB_READER=model/ft4.onnx with the one before
"""
import dataclasses
import json
import sys
import time
from pathlib import Path

import numpy as np
from ketab_ocr import KetabOCR
from ketab_ocr.book import convert, load_models
from PIL import Image

from job import LIB, MODEL, WORK, ids
from ketab_words import words


def models_with_reader():
    models = load_models()
    if str(MODEL) == "stock":
        return models, "stock"
    if not MODEL.exists():
        sys.exit(f"reader model not found: {MODEL}")
    return dataclasses.replace(models, reader=KetabOCR(str(MODEL))), MODEL.stem


def share(text: str, box) -> list[list]:
    """Words of a line spread over its box by letters, right to left: when the letter positions are not usable."""
    ws = text.split()
    n = sum(len(w) for w in ws) or 1
    x1, out = box[2], []
    for w in ws:
        x0 = x1 - (box[2] - box[0]) * len(w) / n
        out.append([w, round(x0), round(x1)])
        x1 = x0
    return out


def build(book_id: str, models, reader: str) -> None:
    d = LIB / book_id
    old = json.loads((d / "raw.json").read_text(encoding="utf-8"))
    imgs = [d / p["img"] for p in old["pages"]]
    t0 = time.perf_counter()
    res = convert(imgs, WORK / book_id, models=models, title=old["title"])
    pages, by_name = [], {p.name: p for p in res.pages}
    for p_old, img in zip(old["pages"], imgs):
        page = by_name.get(img.stem) or next(p for k, p in by_name.items() if k.endswith(img.stem))
        gray = np.asarray(Image.open(img).convert("L"))
        lines = []
        for line in page.in_order():
            box = [int(v) for v in line.box]
            text, ws, conf, lx = (words(models.reader, gray, box) if line.reader == "ketab"
                                  else (line.text, [], 1.0, []))
            if not (text == line.text and ws):
                ws, lx = share(line.text, box), None
            if ws:
                lines.append(dict(box=box, conf=round(conf, 3), role=str(line.role), words=[list(w) for w in ws],
                                  **({"lx": lx} if lx and any(lx) else {})))
        pages.append(dict(n=p_old["n"], img=p_old["img"], w=p_old["w"], h=p_old["h"], lines=lines))
    raw = dict(id=old["id"], title=old["title"], author=old["author"], engine="ketab", reader=reader, pages=pages)
    for name in ("raw-ocr.json", "raw.json"):
        (d / name).write_text(json.dumps(raw, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{book_id}: {len(pages)} pages in {time.perf_counter() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    models, reader = models_with_reader()
    for book_id in ids(sys.argv[1:]):
        build(book_id, models, reader)
