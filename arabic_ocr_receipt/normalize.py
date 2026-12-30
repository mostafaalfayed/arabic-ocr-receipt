"""تنظيف نص فاتورة خارج من OCR عربي قبل قراءته."""

from __future__ import annotations

import re

ARABIC_INDIC = "٠١٢٣٤٥٦٧٨٩"
EXTENDED_INDIC = "۰۱۲۳۴۵۶۷۸۹"
ASCII_DIGITS = "0123456789"

_DIGITS = str.maketrans(ARABIC_INDIC + EXTENDED_INDIC, ASCII_DIGITS + ASCII_DIGITS)

TATWEEL = "\u0640"
_DIACRITICS = re.compile(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed]")
_BIDI = re.compile(r"[\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff]")
_SPACES = re.compile(r"[ \t\u00a0\u2000-\u200a\u202f\u205f]+")
_ARABIC_LETTER = "\u0621-\u064a"
#: حروف مفصولة بمسافات: «م ج م و ع» → «مجموع». تلات حروف على الأقل عشان منلمسش «و» أو «أ ب».
_SEPARATED = re.compile(rf"(?<!\S)(?:[{_ARABIC_LETTER}]{{1,2}}\s){{2,}}[{_ARABIC_LETTER}]{{1,2}}(?!\S)")
_ALEF = re.compile("[إأآٱ]")
_HAMZA_YA = re.compile("[ىئ]")
_TA_MARBUTA = re.compile("ة")


def to_ascii_digits(text: str) -> str:
    """الأرقام العربية والفارسية → أرقام غربية."""
    return str(text).translate(_DIGITS)


def strip_bidi(text: str) -> str:
    """شيل علامات الاتجاه غير المرئية اللي OCR بيرميها في النص."""
    return _BIDI.sub("", str(text))


def strip_diacritics(text: str) -> str:
    """شيل التشكيل والكشيدة."""
    return _DIACRITICS.sub("", str(text)).replace(TATWEEL, "")


def collapse_spaces(text: str) -> str:
    return _SPACES.sub(" ", str(text)).strip()


def join_separated_letters(text: str) -> str:
    """لزق الحروف اللي OCR فصلها بمسافات: «ا ل ج م و ع» → «الجموع»."""
    def rebuild(match):
        tokens = match.group(0).split()
        # لازم يكون فيها تلات حروف مفرّدة على الأقل، عشان منلمسش «من هو في»
        if sum(1 for token in tokens if len(token) == 1) < 3:
            return match.group(0)
        words = []
        current = ""
        for token in tokens:
            # «ال» بتلزق بالكلمة اللي بعدها مش اللي قبلها
            if token == "ال" and len(current) >= 2:
                words.append(current)
                current = token
            else:
                current += token
        if current:
            words.append(current)
        return " ".join(words)

    return _SEPARATED.sub(rebuild, str(text))


def clean(text: str) -> str:
    """تنظيف سطر واحد: اتجاه، تشكيل، كشيدة، حروف مفصولة، مسافات."""
    value = strip_bidi(text)
    value = strip_diacritics(value)
    value = join_separated_letters(value)
    return collapse_spaces(value)


def clean_lines(text: str) -> list:
    """تنظيف كل السطور وإسقاط الفاضي منها."""
    return [line for line in (clean(raw) for raw in str(text).splitlines()) if line]


def normalize_for_match(text: str) -> str:
    """صيغة موحّدة للمقارنة بس: همزات، ياء، تاء مربوطة، أرقام، حروف صغيرة."""
    value = clean(text)
    value = to_ascii_digits(value)
    value = _ALEF.sub("ا", value)
    value = _HAMZA_YA.sub("ي", value)
    value = _TA_MARBUTA.sub("ه", value)
    return collapse_spaces(value).lower()
