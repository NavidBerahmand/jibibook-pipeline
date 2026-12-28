"""Persian character forms, and the letters of a text with its spacing and punctuation taken away."""
import unicodedata

ZWNJ, TATWEEL = "\u200c", "\u0640"
FORMS = str.maketrans({"\u064a": "\u06cc", "\u0649": "\u06cc", "\u0643": "\u06a9",  # Arabic ye, alef maksura, kaf
                       "\u06c0": "\u0647\u0654",  # ۀ as the standard writes it, he + hamza above
                       **{chr(0x660 + d): chr(0x6f0 + d) for d in range(10)}})  # Arabic-Indic digits


def persian(text: str) -> str:
    """Arabic letter and digit forms as Persian, and the kashida stretch inside a word taken out (a tatweel
    standing alone is a dash; tidy.tidy_punct turns it into «—»)."""
    text = text.translate(FORMS)
    return " ".join(w.replace(TATWEEL, "") if w.strip(TATWEEL) else w for w in text.split(" "))


def letters(text: str) -> str:
    """What the editor may never change: letters, diacritics and digits, in order. Spaces, half-spaces,
    punctuation and the kashida are free."""
    return "".join(c for c in persian(text) if c != TATWEEL and unicodedata.category(c)[0] in "LMN")
