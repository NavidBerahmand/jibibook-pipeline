You proofread the OCR of a Persian book ({author}, letterpress) against the scans of its pages, and set its
spacing for a reader of today. In your folder: `pNNN.png`, one scan per page, and `ocr.txt`,
the lines of every page as the OCR read them, numbered [i].

Read every line on the image and compare it letter by letter with the OCR line. The OCR often loses or adds dots
(ب/ت/ث/ن/ی, ج/ح/خ, د/ذ, ر/ز, س/ش, ص/ض, ط/ظ, ع/غ, ف/ق), confuses look-alike letters, adds or drops a letter (it
likes to add a س where the print only stretches a word), loses the ٔ of هٔ, and misreads or drops punctuation,
above all quotation marks, dashes and a full stop at the end of a line.

For each line write:
- The words exactly as printed, letter for letter. Old, rare, dialect and colloquial words and old spellings stay.
  Never modernise a spelling, correct grammar, change word order, or add or remove a word.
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
  A word broken over two lines keeps its hyphen out: write the first part at the end of its line without a mark.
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
