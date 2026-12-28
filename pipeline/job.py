"""Where things are. A job is one round of new books (usually one author): jobs/<name>/, named by the JOB variable.

jobs/<name>/
  job.json      author, search terms, and the books: {id: {title, naskban, cover, spread, ...}}
  front.json    front matter, chapters and headings, set by hand (format: edits.py)
  fixes.json    corrections checked by eye on the scan, laid over the proofreader's answers (format: apply.py)
  catalog.json  optional, {id: {shelf, blurb}}: subject and description of the EPUB
  covers/       optional, <id>.jpg: the cover of the EPUB
  special/      one-off scripts a single book needed
  (made by the pipeline, not in git)  found.json  pdf/  library/<id>/  work/  proof/  answers/  draft/  out/

Options of a book in job.json, all but title optional:
  naskban     its number on Naskban, for fetch.py; without one, put pdf/<id>.pdf there by hand
  cover       the PDF page that is the cover (left out of the text); 0 or missing: none
  spread      true when one PDF page holds two book pages
  skip        pages not worth proofreading: covers, imprints, the publisher's lists ("drop" in front.json removes them)
  skip_proof  pages whose text is already final, so the proofreader's answer is not used
  replace     {"wrong": "right"} spelled the same way all through the book
  words       {"کلاسها": "کلاس‌ها"} the same, for whole words only
  no_notes    true for a screenplay: its scene openings at the foot of a page («۱۲ — حیاط») are no footnotes
  no_sections true when no section carries a number of its own, only an ornament the OCR may read as one
  notes       "bracket" when footnotes open with «۱)» or «۱—» and are set as large as the text, so size cannot find them
  typed       a typed copy, JSON in the job's folder, used by witness.py to settle the lines it agrees with
  hamza       true when the typist set a loose ء for the ٔ of هٔ
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if not os.environ.get("JOB"):
    sys.exit("set JOB to the job's name, or use ./run.sh JOB STEP")
JOB = ROOT / "jobs" / os.environ["JOB"]
if not (JOB / "job.json").exists():
    sys.exit(f"no {JOB / 'job.json'}")
CONF = json.loads((JOB / "job.json").read_text(encoding="utf-8"))
AUTHOR, BOOKS = CONF["author"], CONF["books"]
PDF, LIB, WORK, PROOF, ANSWERS, DRAFT = (JOB / d for d in ("pdf", "library", "work", "proof", "answers", "draft"))
MODEL = Path(os.environ.get("KETAB_READER") or ROOT / "model" / "ft4.onnx")
SITE = Path(os.environ.get("JIBIBOOK_TEXTS") or ROOT.parent / "jibibook-texts")  # finished books, library/<id>/text.json: a clone of jibibook-texts


def ids(args: list[str]) -> list[str]:
    unknown = [a for a in args if a not in BOOKS]
    if unknown:
        sys.exit(f"not in job.json: {', '.join(unknown)}")
    return args or list(BOOKS)


def load(path: Path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default
