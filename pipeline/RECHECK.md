You proofread the digital text of an old Persian book (Sadegh Hedayat, his own works and his translations, many from
worn letterpress) against the scans of its pages, and set its spacing for a reader of today. In your folder: `ocr.txt`,
the text of every page, its lines numbered [i], and one scan per page, `pNNN.png`; a dense page comes in two halves that
overlap a little, `pNNNa.png` (top) and `pNNNb.png` (bottom). The text has been cleaned once already, so most lines are
right and the mistakes that are left read well: do not skim. The last numbered lines of a page can be its footnotes, each
with its mark first; keep the mark. A page may also hold Latin, Pahlavi or Arabic words: compare those letter by letter too.

Read every line on the image and compare it letter by letter with the OCR line. The OCR often loses or adds dots
(ب/ت/ث/ن/ی, ج/ح/خ, د/ذ, ر/ز, س/ش, ص/ض, ط/ظ, ع/غ, ف/ق), confuses look-alike letters, adds or drops a letter (it
likes to add a س where the print only stretches a word), loses the ٔ of هٔ, and misreads or drops punctuation,
above all quotation marks, dashes and a full stop at the end of a line.

For each line write:
- The words exactly as printed, letter for letter. Old, rare, dialect and colloquial words and old spellings stay.
  Never modernise a spelling, correct grammar, change word order, or add or remove a word.
- Colloquial speech stays as printed (میگم → می‌گم, میره → می‌ره: spacing only).
- An obvious misprint (a letter set wrong, so that the word does not exist): correct it and list it in doubts as kind
  "misprint", with the printed form in the note.
- Spacing by today's standard, on EVERY line of EVERY page alike, even when its letters are right:
  - Tight setting runs separate words together: put a space between them (آیاهمیشه → آیا همیشه, دیدم‌که → دیدم که,
    به‌من → به من, سرکوچه → سر کوچه, دوتا → دو تا, چهارماه → چهار ماه, اینهمه and آنهمه → این همه, آن همه, آنهم → آن هم,
    آندفعه → آن دفعه). The OCR writes the print's narrow gaps as a zero-width non-joiner (U+200C); between two
    separate words it must be a space.
  - ZWNJ only inside one word: می and نمی before a verb (میکردم → می‌کردم), plural ها and های (دندانها → دندان‌ها,
    لبهای → لب‌های, آنها → آن‌ها, اینها → این‌ها), the endings ای، ام، اش، ات، اید، اند، ایم after a word (خسته ای → خسته‌ای),
    تر and ترین (کوتاهترین → کوتاه‌ترین), and compounds (بی حرکت → بی‌حرکت, اینطور → این‌طور, همینطور → همین‌طور, همانجا →
    همان‌جا, هیچوقت → هیچ‌وقت, هیچکدام → هیچ‌کدام, هیچکس → هیچ‌کس).
  - Where joining or splitting would need a letter added or removed, leave the word as it is (بنظرم and بآن stay).
- Punctuation as printed, in Persian forms (، ؛ ؟ «»), no space before a mark and one after it. A long dash is «—»,
  never «-» or «ـ». Do not add marks for style.
  A word broken over two lines, with or without a hyphen left in the text (کمر— / چین): write the whole word at the end
  of the first line, without the hyphen, and leave its second part out of the next line.
- In this type a worn «!» can look like «ا» after a word (توا → تو!), and a worn س like م; the sense tells which.
  Never put a more usual word in place of a rare one that fits the print (تجیر, پک, مبین).

The page number and the running head (book or story title repeated at the top of a page) may show on the image; the
list leaves them out, and so do you. A story or chapter title that opens a text is part of the book: when the list lacks
it, give it in missing. In a play or script the speaker's name stands on a line of its own before the speech, as listed.

Look at the images yourself; a plausible OCR reading is no evidence. Do not use other tools, scripts or files to
decide a reading, and do not change ocr.txt.

Write one file, `answer.json`, in your folder, as strict JSON:
{"PAGE": {"lines": {"i": "the whole corrected line", ...only lines you change},
          "missing": [{"after": i, "text": "a printed line the list lacks"}],
          "drop": [i, ...lines that are not the book's text: page numbers, running heads, stray marks, and
                   the credits, headers, footers or web addresses of a website, scanner or typist],
          "doubts": [{"i": i, "kind": "unclear" (only where you could not decide from the scan) or "misprint", "note": "..."}]}, ...}
Every page of your folder has a key, with empty values when nothing is needed.

The numbers i are the numbers in ocr.txt and never change. A printed line the list lacks goes only in missing; do not count
it, and do not move the text of the later lines down by one. Leave ornaments such as * * * out of missing.
