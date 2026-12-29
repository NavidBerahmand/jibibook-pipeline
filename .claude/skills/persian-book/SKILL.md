---
name: persian-book
description: Turn a scanned Persian book (a PDF or page images of a printed book) into clean, proofread text, EPUB and Markdown with this repository's pipeline. Use when someone wants to make, OCR, proofread, clean up or continue a Persian book from its scan, or asks things like «این کتاب را بساز», «از این اسکن EPUB بساز», «کتاب را نمونه‌خوانی کن».
argument-hint: "[PDF path or book title]"
---

# Make a Persian book from its scan

What was asked for, if anything was typed after the command: $ARGUMENTS

`README.md` at the root of this repository is the method. Read it in full before the first step and follow it; this file
only says how to drive it. Where the two differ, README.md wins. Do not invent another way to read or correct a book.
Talk to the person in their own language.

## Rules that hold in every step

- Never change a word, an old spelling, the word order or a sentence. Only spacing, half-spaces, punctuation and Arabic
  letter forms are modernised.
- When a word looks wrong, look at the scan (`look`). Never fill in missing text from the web, from another edition or
  from memory. If the scan cannot be read, say where and leave it to the person.
- Keep the author's own text only. What the publisher, the typist or a website added is left out.
- Scans, page images and typed copies stay on this computer. `.gitignore` leaves the made folders out; never force them in.
- Before any work on a book, ask whether the person may use and publish it where they live. Do not decide that for them.

## Before the first book

1. `run.sh` needs `zsh`. Check that `.venv` and `.venv-ketab` exist, or that `PY` and `PY_KETAB` are set. If not, show the
   person the set-up commands in README.md and run them once they agree: they download packages, and Ketab fetches its
   layout models on its first run.
2. The word checks (`suspects`, `oov`, `witness`) compare with finished books: a clone of
   `https://github.com/NavidBerahmand/jibibook-texts` beside this folder, or its path in `JIBIBOOK_TEXTS`.
3. The agent type `persian-proofreader` comes with this repository. If it is not in your list of agents, Claude Code was
   not opened in this folder: ask the person to open it here. Do not put another agent or model in its place.

## Pick up where the work stands

Look before you run anything; a book may be half done. For job `JOB` and book `ID`, under `jobs/JOB/`:

| This is there | This is done |
|---|---|
| `job.json` with the book in `books` | the job is set up |
| `pdf/ID.pdf` | the scan is in hand |
| `library/ID/pages/` | `scan` |
| `library/ID/raw-ocr.json` | `read` |
| the book in `proof/index.json` | `batches` or `witness` |
| `answer.json` in every `proof/NNN/` | proofreading; `check` confirms it |
| `answers/ID.json` | `apply --write` |
| `library/ID/text.json` | `tidy` |
| the book in `front.json` | contents and chapters |
| `out/ID.epub`, `out/ID.md` | `epub`, `export` |

Nothing on disk shows whether `stops` ran. If there are no batches yet, run it before you cut them.

**Once proofreading has begun, never run `read`, `stops`, `batches` or a script in `special/` again for that book.** The
answers point at line numbers, and a new reading breaks them.

## The steps

A command is `./run.sh JOB STEP ID`; `find`, `check`, `apply` and `suspects` take no `ID`, `look` and `sample` take their
own arguments (top of the script). Run `read` in the background, one book at a time: it is slow. After each step
read what it printed before you go on.

1. **Set up.** Make `jobs/JOB/job.json` (README, steps 1 and 2; options at the top of `pipeline/job.py`). A PDF the
   person has goes to `jobs/JOB/pdf/ID.pdf`. Otherwise use `find`, let the person choose the book, then `fetch`.
2. **Look at the PDF.** Find the cover page (`cover`), whether one PDF page holds two book pages (`spread`), pages not
   worth proofreading (`skip`), and pages torn, missing or out of order. Tell the person about missing pages now.
3. **`scan`, `read`, `stops`**, in that order.
4. **`batches`**, or `witness` when the job has a typed copy of the book.
5. **Proofread.** Say how many batches there are and that they use the person's Claude Code allowance, and wait for a yes.
   Then follow the message in README.md, steps 6 and 7, word for word, with this job's name in it: the same agent type,
   no model override, the same prompt, about 12 at a time. While this runs, do not read the images or the answers
   yourself. Run `check` every 25 batches and at the end. On a usage limit, stop and say which batches are left.
6. **`apply`, `suspects`.** Check each doubtful change on the scan with `look`. Write only what you saw there into
   `fixes.json` (format at the top of `pipeline/apply.py`), then `apply --write`.
7. **`tidy`, `heads`, `gaps`, `oov`.** Read `library/ID/report.txt` wherever `CHECK` is printed. `heads` is a must for a
   play or a screenplay. After every change to `fixes.json` run `apply --write` and `tidy` again.
8. **`draft`.** It is only a guess: compare it with the page images, write the book's entry in `front.json` (format at the
   top of `pipeline/edits.py`), and run `tidy` again.
9. **Count the errors.** Make a `sample` and give `work/sample/` to a fresh agent, without telling it that errors were
   planted. Keep `work/planted.json` from it; if that list is empty, sample more pages. Look at each finding on the scan and correct the real ones. If it missed
   the planted errors, its count means nothing.
10. **`epub`, `export`.** A cover is optional: `jobs/JOB/covers/ID.jpg`.

A finished text that only has to be compared with its scan goes another way: README.md, «بازخوانی کتابی که آماده است».

## Before you say it is done

Check the finished book against the scan: the contents, the footnotes, the first and the last page, and a few pages picked
at random. Then tell the person where the files are, how many errors the sample found in how many words, and every place
that is missing or could not be read.
