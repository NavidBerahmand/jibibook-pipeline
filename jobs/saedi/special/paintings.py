"""«کلاته نان» prints its text over yellow and red paintings, and once white on black. The red channel holds the ink and
drops the paint; run after scan, before read."""
import json
import sys
from pathlib import Path

import pypdfium2 as pdfium
import numpy as np
from PIL import Image, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "pipeline"))
from bilevel import save_page

D = ROOT / "jobs/saedi/library/kalate-nan"
doc = pdfium.PdfDocument(ROOT / "jobs/saedi/pdf/kalate-nan.pdf")
raw = json.loads((D / "raw.json").read_text())
for p in raw["pages"]:
    red = doc[p["n"] - 1].render(scale=4).to_pil().convert("RGB").getchannel("R")
    if p["n"] == 9:
        red = ImageOps.invert(red)
    red = red.resize((1500, 1500 * red.height // red.width), Image.LANCZOS)
    if p["n"] in (2, 11, 12):  # paint of uneven darkness: ink is what is much darker than its surroundings
        a = np.asarray(red.filter(ImageFilter.GaussianBlur(1)), float)
        ground = np.asarray(red.filter(ImageFilter.GaussianBlur(28)), float)
        red = Image.fromarray(np.clip((a / ground - .42) / .42 * 255, 0, 255).astype("uint8"))
    save_page(ImageOps.autocontrast(red, cutoff=0 if p["n"] in (2, 11, 12) else 2).convert("RGB"), D / p["img"])
    p.update(w=red.width, h=red.height, lines=[])
(D / "raw.json").write_text(json.dumps(raw, ensure_ascii=False))
(D / "raw-ocr.json").unlink(missing_ok=True)
