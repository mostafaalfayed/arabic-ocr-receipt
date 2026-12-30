"""قراءة المبالغ والعملات من نص فاتورة عربي."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from .normalize import normalize_for_match, to_ascii_digits

ARABIC_DECIMAL = "\u066b"  # ٫
ARABIC_THOUSANDS = "\u066c"  # ٬

#: كلمات بتدل على الإجمالي، بصيغة موحّدة (normalize_for_match).
TOTAL_LABELS = (
    "الاجمالي",
    "اجمالي",
    "المجموع",
    "مجموع",
    "الصافي",
    "الخالص",
    "المطلوب",
    "الجملة",
    "الاجمالي الكلي",
    "grand total",
    "total",
    "amount due",
    "balance due",
)

#: كلمات بتدل على الضريبة أو الخدمة، عشان مانحسبهاش إجمالي.
TAX_LABELS = ("ضريبه", "ضريبة", "vat", "tax", "خدمه", "خدمة", "service")

CURRENCIES = (
    ("EGP", ("ج.م", "ج م", "جنيه", "جنيهات", "egp", "le")),
    ("SAR", ("ر.س", "ريال", "ريالات", "sar", "sr")),
    ("AED", ("د.إ", "درهم", "دراهم", "aed")),
    ("KWD", ("د.ك", "دينار كويتي", "kwd")),
    ("QAR", ("ر.ق", "ريال قطري", "qar")),
    ("USD", ("$", "usd", "دولار")),
    ("EUR", ("€", "eur", "يورو")),
)

_NUMBER = re.compile(r"\d(?:[\d.,\u066b\u066c\u00a0 ]*\d)?")
_CURRENCY_PATTERN = re.compile(
    r"(?P<code>ج\.م|ج م|ر\.س|د\.إ|د\.ك|ر\.ق|جنيه|ريال|درهم|دينار|دولار|يورو|\$|€|EGP|SAR|AED|KWD|QAR|USD|EUR)",
    re.IGNORECASE,
)


def parse_amount(value) -> Decimal:
    """يحوّل «١٢٣٫٤٥ ج.م» أو «1,234.56» إلى Decimal. بيرجع None لو مفيش رقم."""
    if isinstance(value, Decimal):
        return value
    if value is None:
        return None
    text = to_ascii_digits(str(value))
    text = text.replace(ARABIC_DECIMAL, ".").replace(ARABIC_THOUSANDS, "")
    text = _CURRENCY_PATTERN.sub(" ", text)
    text = text.replace("\u00a0", " ").strip()
    if not re.search(r"\d", text):
        return None

    text = re.sub(r"[^\d.,\-]", "", text)
    if not text:
        return None

    negative = text.startswith("-")
    text = text.lstrip("-")
    if "," in text and "." in text:
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif "," in text:
        parts = text.split(",")
        thousands = len(parts) > 1 and all(len(part) == 3 for part in parts[1:])
        text = text.replace(",", "") if thousands else text.replace(",", ".")
    elif text.count(".") > 1:
        head, _, tail = text.rpartition(".")
        text = head.replace(".", "") + "." + tail

    text = text.strip(".")
    try:
        number = Decimal(text)
    except InvalidOperation:
        return None
    return -number if negative else number


def find_amounts(text: str) -> list:
    """كل المبالغ في سطر واحد بالترتيب."""
    amounts = []
    for match in _NUMBER.finditer(to_ascii_digits(text)):
        amount = parse_amount(match.group(0))
        if amount is not None:
            amounts.append(amount)
    return amounts


def detect_currency(text: str) -> str:
    """كود العملة اللي ظاهر في الفاتورة، أو None."""
    lowered = to_ascii_digits(text).lower()
    for code, tokens in CURRENCIES:
        for token in tokens:
            if token.isascii():
                if re.search(rf"(?<![a-z]){re.escape(token)}(?![a-z])", lowered):
                    return code
            elif token in lowered:
                return code
    return None


def is_total_line(line: str) -> bool:
    key = normalize_for_match(line)
    return any(label in key for label in TOTAL_LABELS)


def is_tax_line(line: str) -> bool:
    key = normalize_for_match(line)
    return any(label in key for label in TAX_LABELS)


def find_total(lines) -> dict:
    """الإجمالي: من السطر اللي مكتوب عليه، وإلا أكبر مبلغ في الفاتورة."""
    labelled = []
    for index, line in enumerate(lines):
        if is_total_line(line) and not is_tax_line(line):
            amounts = find_amounts(line)
            if amounts:
                labelled.append({"index": index, "line": line, "amount": amounts[-1]})

    if labelled:
        chosen = labelled[-1]
        return {
            "amount": chosen["amount"],
            "line": chosen["line"],
            "line_index": chosen["index"],
            "source": "label",
            "confidence": "high",
        }

    fallback = []
    for index, line in enumerate(lines):
        for amount in find_amounts(line):
            fallback.append({"index": index, "line": line, "amount": amount})

    if not fallback:
        return {"amount": None, "line": None, "line_index": None, "source": "none", "confidence": "low"}

    chosen = max(fallback, key=lambda item: item["amount"])
    return {
        "amount": chosen["amount"],
        "line": chosen["line"],
        "line_index": chosen["index"],
        "source": "max",
        "confidence": "low",
    }
