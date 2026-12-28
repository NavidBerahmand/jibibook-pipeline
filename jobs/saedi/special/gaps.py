"""Pages Naskban's scans lack, typed by eye from other printings (pdf/other/) and laid into raw.json as read lines.

azadaran-e-bayal page 5 (printed 6) from the first printing; shabneshini, end of «چتر» (printed 36 to 38), from the newer
Negah edition, spelled and quoted the way our printing does it. Run once after read: JOB=saedi python special/gaps.py
A paragraph becomes lines of up to WIDE letters whose boxes carry its indent and its short last line, which is how tidy.py
tells paragraphs apart. A text starting with «+» goes on from the paragraph before it.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "pipeline"))
from job import LIB  # noqa: E402

WIDE = 62
BAYAL = """۱
کدخدا که از خانه آمد بیرون، پاپاخ، سگ اربابی از روی دیوار باغ شروع کرد به وق وق و پرید توی کوچه. سگ‌های دیگر که روی بام‌های کوتاه بَیَل خوابیده بودند سرشان را بلند کردند و خرناسه کشیدند و کدخدا را دیدند که با هیکل دراز توی مهتاب راه می‌رود. سرشان را گذاشتند رو پاهاشان و دوباره خوابیدند.
کدخدا ایستاد و گوش داد: صدای زنگوله از بیرون ده شنیده می‌شد. صدای خفه و مضطربی که دور می‌شد و نزدیک می‌شد و دور ده چرخ می‌زد. پنجره‌ها همه تاریک بود. بَیَلی‌ها خوابیده بودند. آن‌هایی هم که بیدار بودند، نشسته بودند توی تاریکی و مهتاب را تماشا می‌کردند.
پاپاخ آمد و ایستاد کنار کدخدا و بو کشید. کدخدا ایستاده بود گوش می‌داد تا صدای زنگوله دور شد. آمد طرف استخر و پاپاخ هم بدنبالش. کنار استخر که رسیدند پنجرهٔ کوچکی باز شد، کلهٔ مردی آمد بیرون.
کله توی تاریکی جنبید و گفت: «کدخدا، نصف شبه، کجا>"""
CHATR = """+می‌آمد جلو می‌دوید.
— آقا، آقا!»
— کجا؟»
— ایستگاه.»
— کدوم ایستگاه؟»
— چیز... چیز...»
تاکسی رد شده بود.
— کجا می‌خوای بری؟»
— پشت... پشت...»
— ما پشت نمی‌ریم.»
تاکسی ناپدید می‌شد.
— ممکنه بنده‌رو برسونید؟»
— کجا؟»
— خونه‌مون.»
— خونه‌تون کجاس؟»
— زیاد دور نیست. پشت خزانه.»
— زکی.»
چارهٔ دیگری نبود، آقای حسنی پای پیاده راه افتاد، با ارادهٔ قوی خود را به سیلاب زد. باران، باران بی‌پدر و مادر، آقای حسنی را خیس و سنگین کرده بود. آقای حسنی با سماجت باورنکردنی، حاضر نبود تودهٔ خمیری بادکرده را که در آغوش داشت به هیچ صورتی از دست بدهد.
مقابل خانه که رسید، دیگر نای آن را نداشت که روپا بایستد. چند لگد به در کوبید و به دیوار تکیه کرد تا نفسی تازه کند. آن‌گاه خشمگین کوبهٔ در را به صدا درآورد. لحظه‌ای بعد، صدای پائی شنیده شد که دوان‌دوان پشت در آمد.
— کیه؟ کیه؟»
— وا کن!»
زنش که فانوسی به دست داشت در را نیمه‌باز کرد و تا آقای حسنی را شناخت، چند قدم عقب رفت.
— اوا، چته؟ چرا هم‌چی شده‌ای؟ این چه ریختیه پیدا کرده‌ای؟»
— چراغا روشن نیس؟»
— از ظهر برق رفته. چه اتفاقی افتاده؟ زمین خوردی؟»
آقای حسنی وارد شد و هم‌چنان که بسته‌ها را در آغوش داشت به دیوار تکیه داد و گفت:
— ماشین نبود، تاکسی نبود، هیشکی سوارم نکرد، دارم می‌میرم. همه‌اش پیاده اومدم. باران پدرمو درآورده. چترمو زدند، دزدیدند، زیر باران موندم، زیر گل موندم، خیس شدم، خسته شدم، بیچاره شدم.» و اشک چشم‌هایش را پر کرد.
اما زن آقای حسنی بی‌آن‌که حرفی بزند، جلو آمد و فانوس را بالا گرفت و بسته‌ها را زیر نگاه متعجب شوهرش جابه‌جا کرد. چتر روی بازوی آقای حسنی نمایان شد."""


def rows(text: str) -> list[tuple[str, bool, bool]]:
    """(line, starts a paragraph, ends one). «>» at the end: the paragraph goes on over the page."""
    out = []
    for par in text.split("\n"):
        goes_on, open_end = par.startswith("+"), par.endswith(">")
        lines = [""]
        for w in par.strip("+>").split():
            if len(lines[-1]) + len(w) > WIDE:
                lines.append("")
            lines[-1] = f"{lines[-1]} {w}".strip()
        out += [(l, i == 0 and not goes_on, i == len(lines) - 1 and not open_end) for i, l in enumerate(lines)]
    return out


def lay(text: str, left: int, right: int, y: int, h: int) -> list[dict]:
    out = []
    for t, s, e in rows(text):
        r = right - (2 * h if s else 0)
        # A last line never comes nearer the margin than three heights, so it always reads as short.
        l = max(left + 3 * h, r - len(t) * (right - left) // WIDE) if e else left
        parts, x, step = t.split(), r, (r - l) / len(t)
        words = []
        for w in parts:
            words.append([w, round(x - len(w) * step), round(x)])
            x -= (len(w) + 1) * step
        out.append(dict(box=[l, y, r, y + h], conf=1.0, role="body", words=words, typed=True))
        y += round(1.3 * h)
    return out


def main() -> None:
    f = LIB / "azadaran-e-bayal" / "raw.json"
    raw = json.loads(f.read_text(encoding="utf-8"))
    raw["pages"] = [p for p in raw["pages"] if p["n"] != 5]
    raw["pages"].append(dict(n=5, img="pages/p005.webp", w=1200, h=1801, lines=lay(BAYAL, 140, 1045, 560, 60)))
    raw["pages"].sort(key=lambda p: p["n"])
    f.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")

    f = LIB / "shabneshini" / "raw.json"
    raw = json.loads(f.read_text(encoding="utf-8"))
    page = next(p for p in raw["pages"] if p["n"] == 28)
    page["lines"] = [l for l in page["lines"] if not l.get("typed")]
    page["lines"] += lay(CHATR, 120, 1262, 2110, 70)
    f.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
