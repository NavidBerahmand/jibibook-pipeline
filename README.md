# پایپلاین کتاب جیبی

روش و ابزار ساختن کتاب الکترونیکی تمیز از اسکن کتاب‌های چاپ سربی فارسی: خواندن، نمونه‌خوانی از روی اسکن، تمیز کردن و ساختن `EPUB`. کتاب‌های [jibibook.com](https://jibibook.com) با همین روش آماده شده‌اند.

*Tools and method for turning scans of Persian letterpress books into clean text and EPUB: OCR (Ketab with our fine-tuned reader), proofreading against the scan with Claude Code, clean-up, chapters, EPUB and Markdown. It includes a Claude Code skill, `/persian-book`, that drives the whole process. The documentation is in Persian; the code comments are in English.*

این‌ها در این مخزن نیستند: سایت و کتاب‌خوان، طراحی جلدها، اسکن کتاب‌ها. متن کتاب‌های آماده در مخزن [jibibook-texts](https://github.com/NavidBerahmand/jibibook-texts) است.

## خلاصه

| مرحله | چه می‌شود | دستور |
|---|---|---|
| ۱ | فهرست کتاب‌های نویسنده در نسکبان | `find` |
| ۲ | انتخاب کتاب‌ها و گرفتن `PDF` | `fetch` |
| ۳ | تبدیل `PDF` به تصویر صفحه‌ها | `scan` |
| ۴ | خواندن متن با `Ketab` و مدل `ft5` | `read` |
| ۵ | برداشتن نقطه‌های اضافهٔ ته خط | `stops` |
| ۶ | بریدن کتاب به دسته‌های پنج‌صفحه‌ای | `batches`، یا `witness` اگر متن تایپ‌شده هست |
| ۷ | نمونه‌خوانی از روی اسکن با `Sonnet 5.6` | داخل `Claude Code` |
| ۸ | جمع کردن جواب‌ها و بازبینی دستی | `check`، `apply`، `suspects`، `look` |
| ۹ | تمیز کردن متن | `tidy`، `heads`، `oov` |
| ۱۰ | فهرست، فصل‌ها و صفحه‌های اضافه | `draft`، سپس `front.json` |
| ۱۱ | ساختن `EPUB` و `Markdown` | `epub`، `export` |

هر دستور این شکل را دارد: `./run.sh JOB STEP [ID ...]`. اگر `ID` ندهید، روی همهٔ کتاب‌های آن کار اجرا می‌شود.

## با `skill` در `Claude Code`

این مخزن یک `skill` برای `Claude Code` دارد که همین مرحله‌ها را با شما پیش می‌برد: [.claude/skills/persian-book/SKILL.md](.claude/skills/persian-book/SKILL.md). مخزن را بگیرید، پوشه‌اش را در `Claude Code` باز کنید و بنویسید:

```text
/persian-book نشانی فایل PDF یا نام کتاب
```

یا فقط بگویید «از این اسکن کتاب بساز». پیش از نمونه‌خوانی، که از سهمیهٔ اکانت شما خرج می‌کند، از شما می‌پرسد.

## راه‌اندازی، فقط بار اول

```bash
python3.13 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements.txt
```

```bash
python3.12 -m venv .venv-ketab
```

```bash
.venv-ketab/bin/pip install -r requirements-ketab.txt
```

`suspects`، `oov` و `witness` کلمه‌ها را با کتاب‌های آماده مقایسه می‌کنند. مخزن `jibibook-texts` را کنار این پوشه بگذارید. اگر جای دیگری است، نشانی‌اش را در `JIBIBOOK_TEXTS` بنویسید.

`Ketab` بار اول مدل‌های چیدمان صفحه را خودش می‌گیرد (حدود ۲۸۰ مگابایت). مدل خواندن خط در `model/ft5.onnx` است: همان مدل `Ketab` که کمی بیشتر آموزشش داده‌ایم.

## قانون‌ها

- **حق نشر:** پیش از انتشار هر کتاب، وضعیت حقوقی آن را در کشور خودتان بررسی کنید.
- **فقط متن نویسنده:** یادداشت ناشر، تایپیست، سایت و فهرست کتاب‌های دیگر حذف می‌شود.
- **کلمه‌ها دست نمی‌خورند:** فاصله، نیم‌فاصله، نشانه‌ها و حروف عربی امروزی می‌شوند. کلمه، املای قدیمی، ترتیب و جمله‌بندی همان می‌ماند.

## ۱ و ۲. پیدا کردن و گرفتن کتاب

یک پوشه در `jobs` بسازید و در آن `job.json` بنویسید. نمونهٔ کامل: [jobs/saedi/job.json](jobs/saedi/job.json). توضیح گزینه‌ها بالای [pipeline/job.py](pipeline/job.py) است.

```json
{
 "author": "غلامحسین ساعدی",
 "people": ["ساعدی", "ساعدي"],
 "titles": ["عزاداران بیل"],
 "books": {}
}
```

```bash
./run.sh saedi find
```

- `find` از صفحهٔ «افراد» نسکبان می‌خواند، چون جست‌وجوی عنوان همهٔ کتاب‌ها را پیدا نمی‌کند. نام را با «ی» و «ي» هر دو بنویسید.
- شماره‌ای که چاپ می‌شود (`naskban`) را با عنوان در `books` بگذارید.
- ناشر و سال نسکبان گاهی غلط است. معیار، صفحهٔ شناسنامهٔ خود اسکن است.
- کتابی که در نسکبان نیست: `PDF` آن را با نام `pdf/<id>.pdf` در پوشهٔ همان کار بگذارید.

بعد از انتخاب:

```bash
./run.sh saedi fetch
```

**پیش از ادامه `PDF` را نگاه کنید:** جلد کدام صفحه است (`cover`)؟ هر صفحهٔ `PDF` دو صفحهٔ کتاب است (`spread`)؟ صفحه‌ای پاره یا گم است؟

## ۳ تا ۵. اسکن، خواندن، نقطه‌ها

```bash
./run.sh saedi scan
```

```bash
./run.sh saedi read
```

```bash
./run.sh saedi stops
```

- `read` روی همین کامپیوتر اجرا می‌شود و هزینه‌ای ندارد.
- `ft5` خوانندهٔ `v11` خود `Ketab` است که روی حروف سربی خراب و خط‌های اصلاح‌شدهٔ هدایت کمی بیشتر آموزش دیده است. روی ۲۴۰ صفحه از ۱۲ کتابی که در آموزش نبودند، ۲٫۰۴٪ کلمه‌ها را غلط خواند و مدل قبلی، `ft4`، ۲٫۴۳٪ را. `ft4` هنوز در `model` هست: `KETAB_READER=model/ft4.onnx`.
- `Ketab` ته خیلی از خط‌ها نقطه‌ای می‌گذارد که در چاپ نیست. `stops` جوهر روی اسکن را نگاه می‌کند و نقطه‌های بی‌جوهر را برمی‌دارد.

**کتاب‌های خاص** گاهی یک اسکریپت جدا می‌خواهند (`jobs/saedi/special`). این‌ها نمونه‌اند و با `JOB=saedi` اجرا می‌شوند:

| اسکریپت | برای چه | کی اجرا شود |
|---|---|---|
| `paintings.py` | متن روی نقاشی چاپ شده است | بعد از `scan` |
| `order.py` | صفحه‌های اسکن جابه‌جاست | بعد از `read` |
| `gaps.py` | صفحه‌ای در اسکن نیست و از چاپ دیگری آمده | بعد از `read` |
| `speakers.py` | نام گوینده در ستون جداست | بعد از `stops` |

## ۶ و ۷. نمونه‌خوانی

```bash
./run.sh saedi batches
```

هر دسته یک پوشه در `jobs/saedi/proof` است، با متن خوانده‌شده و تصویر پنج صفحه.

از اینجا به بعد `read`، `stops` و اسکریپت‌های خاص را دوباره اجرا نکنید. جواب‌ها به شمارهٔ خط‌ها وابسته‌اند.

این پوشه را در `Claude Code` باز کنید و این پیام را بدهید. با سهمیهٔ اکانت انجام می‌شود، نه با `API`:

```text
Proofread the batches in jobs/saedi/proof, in order, about 12 agents at a time. Use only the persian-proofreader
agent type, with no model override. Skip a batch whose answer.json already exists. Prompt for each, with NNN filled in
and full paths: "Proofread the scanned Persian pages of one folder. First read jobs/saedi/proof/HOWTO.md and follow
it exactly. Your folder is jobs/saedi/proof/NNN. Read ocr.txt first; it names its pages as === page N, and each has
an image pNNN.png (three digits). Then read all of those images together in one parallel step, and write answer.json
once with the Write tool. Work only in that folder. Reply with one word: done."
Never read the images or answers yourself, and write nothing between launches. Every 25 batches and at the end run
./run.sh saedi check, and run a broken batch once more. On a usage limit, stop and say which batches are left.
```

- دستور کار نمونه‌خوان: [pipeline/PROOFREAD.md](pipeline/PROOFREAD.md).
- نمونه‌خوان: [.claude/agents/persian-proofreader.md](.claude/agents/persian-proofreader.md). فقط دو ابزار دارد و مدلش `Sonnet 5.6` با `effort` متوسط است. به همین دلیل سبک و ارزان است.
- نام کوتاه `sonnet` در این کار نسخهٔ ۵٫۵ را اجرا کرد. نام کامل مدل را عوض نکنید.

**وقتی متن تایپ‌شدهٔ کتاب هم هست**، به جای `batches` این را اجرا کنید:

```bash
./run.sh JOB witness ID
```

- متن کتاب باز هم از اسکن می‌آید. نسخهٔ تایپ‌شده کلمه جا می‌اندازد و عوض می‌کند، پس هیچ‌وقت خودش منتشر نمی‌شود.
- خطی که حرف‌ها و نشانه‌هایش در خوانش اسکن و نسخهٔ تایپ‌شده یکی است، تأییدشده به حساب می‌آید. نمونه‌خوان فقط بقیهٔ خط‌ها را می‌بیند.
- نسخهٔ تایپ‌شده در `job.json` با `typed` معرفی می‌شود: یک فایل `JSON` با خط‌های هر صفحه. این فایل را در مخزن نگذارید.
- همان پیام بالا را بدهید، ولی به جای `HOWTO.md` بنویسید `HOWTO-TYPED.md`.
- `apply` خط‌های تأییدشده را خودش اضافه می‌کند و فاصله‌هایشان را با بقیهٔ کتاب یک‌دست می‌کند.
- در امتحان ۲۵ صفحه‌ای مصرف ۴۲٪ کمتر شد. کلمهٔ غلط از ۴ به ۰ رسید، ولی نقطه و ویرگول غلط حدود ۴ تا بود.

## ۸. جمع کردن و بازبینی

```bash
./run.sh saedi apply
```

```bash
./run.sh saedi suspects
```

- `apply` بدون `--write` فقط بررسی می‌کند. تغییرها در `proof/changes.tsv` و تردیدها در `proof/doubts.tsv` می‌آیند.
- `suspects` تغییرهایی را نشان می‌دهد که کلمه‌ای رایج را برداشته‌اند یا کلمه‌ای ناشناس گذاشته‌اند.
- هر مورد مشکوک را روی اسکن ببینید:

```bash
./run.sh saedi look check.png tup 20 3
```

- غلطی را که با چشم تأیید شد در `fixes.json` بنویسید. شکلش بالای [pipeline/apply.py](pipeline/apply.py) است. سپس:

```bash
./run.sh saedi apply --write
```

## ۹. تمیز کردن

```bash
./run.sh saedi tidy
```

```bash
./run.sh saedi oov
```

- `tidy` شماره‌صفحه، سرصفحه و لکه‌ها را برمی‌دارد، پاراگراف‌ها و پاورقی‌ها را مشخص می‌کند و `text.json` را می‌سازد.
- هر چه کنار رفته در `library/<id>/report.txt` با دلیلش هست. اگر جلوی کتاب `CHECK` آمد، همان‌جا را ببینید.
- `heads` خط‌هایی را نشان می‌دهد که `OCR` به‌اشتباه سرصفحه گرفته است، مثل نام گوینده یا خط کوتاه اول صفحه. نمونه‌خوان این خط‌ها را هرگز نمی‌بیند، پس برای نمایشنامه و فیلم‌نامه **حتماً** اجرا کنید. در کار ساعدی حدود ۳۵۰ خط این‌طور جا افتاده بود. موردهای عجیب را روی اسکن ببینید، بعد:

```bash
./run.sh saedi heads --write
```

سپس `apply --write` و `tidy` را دوباره اجرا کنید.

**شمارش غلط، پیش از انتشار:** چند صفحهٔ تصادفی با چند غلط آزمایشی بسازید و بدهید یک عامل تازه با اسکن مقایسه کند. اگر غلط‌های آزمایشی را پیدا کرد، عددش قابل اعتماد است:

```bash
./run.sh saedi sample tup:10 dandil:14
```

**حروف ساییده:** در چاپ کم‌رنگ «م» شبیه «س» می‌شود و کلمهٔ غلط گاهی خودش معنی دارد («سردم» به‌جای «مردم»). کلمه‌هایی را که با عوض کردن این دو حرف پرکاربردتر می‌شوند پیدا کنید، روی اسکن ببینید و در `replace` بنویسید.

- `gaps` جاهایی را نشان می‌دهد که فاصلهٔ دو خط از بقیهٔ صفحه بیشتر است یا زیر خط آخر هنوز نوشته هست. یا آنجا فاصلهٔ بین دو بخش است، که در `fixes.json` با `"+i": "***"` می‌آید، یا `OCR` یک خط را ندیده و باید از روی اسکن اضافه شود. مربع کوچک بین بخش‌ها معمولاً «۵» خوانده می‌شود؛ خود آن خط را هم `"***"` کنید.
- در فیلم‌نامه، شمارهٔ صحنه پایین صفحه ممکن است پاورقی حساب شود. در `job.json` برای آن کتاب `"no_notes": true` بگذارید.
- اگر پاورقی‌ها با «۱)» یا «۱—» شروع می‌شوند و درشتی‌شان مثل متن است، `"notes": "bracket"` بگذارید؛ برنامه وگرنه آن‌ها را از متن جدا نمی‌کند.
- `oov` کلمه‌هایی را نشان می‌دهد که در هیچ کتاب دیگری نیستند و یک نقطه با کلمه‌ای رایج فرق دارند. بیشترشان درست‌اند، پس هیچ‌کدام را بدون دیدن اسکن عوض نکنید.

## ۱۰. فهرست و فصل‌ها

```bash
./run.sh saedi draft
```

پیش‌نویس فصل‌ها و صفحه‌های اضافه با تصویر کوچک صفحه‌ها در پوشهٔ `draft` می‌آید. با چشم بررسی کنید، در `front.json` بنویسید و `tidy` را دوباره اجرا کنید.

- همهٔ گزینه‌ها بالای [pipeline/edits.py](pipeline/edits.py) توضیح داده شده است. نمونه: [jobs/sadeghi/front.json](jobs/sadeghi/front.json).
- پیش از متن هیچ چیز نماند: صفحهٔ حقوق، فهرست چاپی، یادداشت ناشر، پشت جلد.
- پیش‌نویس معمولاً دو اشتباه دارد: مقدمه‌ای را که صفحهٔ عنوانش حذف شده نمی‌بیند، و میان‌تیتر را فصل می‌گیرد.
- در `imprint` فقط `note` بنویسید، یعنی زیرعنوان خود اثر.
- برای نمایشنامه و فیلم‌نامه نام گوینده‌ها را در `solo` و صفحهٔ آدم‌ها را در `list` بنویسید. نام‌ها در `EPUB` پررنگ و در خط جدا می‌آیند. نمونه: [jobs/saedi/front.json](jobs/saedi/front.json).
- کتاب بی‌فصل خودکار با کلمه‌های اول هر بخش فهرست می‌شود.
- اگر چاپ قدیمی گفت‌وگوی با خط تیره را با «»» تنها بسته، در `job.json` برای آن کتاب `"dash": true` بگذارید تا `tidy` آن را بردارد.

## ۱۱. فایل `EPUB` و `Markdown`

```bash
./run.sh saedi epub
```

```bash
./run.sh saedi export
```

- هر دو در `jobs/<job>/out` می‌آیند.
- برای جلد، یک تصویر با نام `jobs/<job>/covers/<id>.jpg` بگذارید. اگر نباشد، `EPUB` بی‌جلد ساخته می‌شود.
- قلم متن «پرستو» است که مجوز آزاد `OFL` دارد.

## بازخوانی کتابی که آماده است

کتابی که قبلاً با روش دیگری آماده شده، دوباره از اول خوانده نمی‌شود. متن آن در `jibibook-texts` صفحه‌به‌صفحه با اسکن مقایسه می‌شود و فقط کلمه‌ها عوض می‌شوند. فصل‌ها، تیترها، پاراگراف‌ها و پاورقی‌ها سر جایشان می‌مانند.

```bash
JOB=hedayat .venv/bin/python pipeline/recheck.py cut
```

- بعد همان پیام نمونه‌خوانی مرحلهٔ ۷ را بدهید، با پوشهٔ `jobs/hedayat/proof`. دستور کارش [pipeline/RECHECK.md](pipeline/RECHECK.md) است.
- صفحهٔ پر از متن به دو نیمه بریده می‌شود تا حروف ریز خوانا بماند.
- `recheck.py apply` تغییرها را در `proof/changes.tsv` نشان می‌دهد. موارد مشکوک را روی اسکن ببینید و در `fixes.json` بنویسید.
- سطری که سر جای خودش نبوده، مثل دو مصراع جابه‌جا، خودکار به جای درستش برمی‌گردد.
- `recheck.py apply --write` متن را در `jibibook-texts` عوض می‌کند. فقط یک بار اجرا شود، چون شمارهٔ سطرها مال متن قبلی است؛ برای تکرار، اول `library` را با `git checkout` برگردانید.
- عنوان فصل‌هایی که در اسکن جور دیگری است در [jobs/hedayat/special/titles.py](jobs/hedayat/special/titles.py) درست می‌شود.

**نتیجه برای ۱۹ کتاب هدایت:** ۵۷۵ دسته، حدود ۸٬۰۰۰ تغییر. در ۴۰ صفحهٔ تصادفی بعد از اصلاح، ۴ کلمه از حدود ۱۲٬۶۰۰ کلمه غلط بود (قبل از آن حدود ۷ در هزار). هر ۲۰ غلط آزمایشی هم پیدا شد.

نمونه: [jobs/hedayat/job.json](jobs/hedayat/job.json).

## مجوز

- کد این مخزن: `AGPL-3.0`، فایل [LICENSE](LICENSE). اگر کد را تغییر بدهید و پخش کنید، یا با آن یک سرویس اینترنتی بسازید، باید کد خودتان را هم با همین مجوز باز بگذارید.
- `model/ft5`، `model/ft4` و `training/train.py`: [Apache-2.0](LICENSES/Apache-2.0.txt). دو مدل از روی مدل‌های `v11` و `v9` پروژهٔ [Ketab OCR](https://github.com/iw4p/ketab-ocr) آموزش دیده‌اند و سومی تغییریافتهٔ کد همان پروژه است. جزئیات در [NOTICE](NOTICE).
- قلم پوشهٔ `fonts` مجوز خودش را دارد: [OFL](fonts/Parastoo-OFL.txt).
- `jobs/*/fixes.json` تکه‌هایی از متن کتاب‌ها را دارد. دربارهٔ حق آن متن‌ها ادعایی نداریم.
- `find` و `fetch` از سایت «نسکبان» می‌خوانند که به این پروژه ربطی ندارد. قانون‌های خود آن سایت را رعایت کنید.
