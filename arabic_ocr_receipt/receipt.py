"""تحويل نص فاتورة خارج من OCR إلى بيانات منظمة."""

from __future__ import annotations

import re
from decimal import Decimal

from .amounts import detect_currency, find_amounts, find_total, is_tax_line, is_total_line
from .dates import find_date, find_time
from .normalize import clean_lines, normalize_for_match

#: كلمات مش هتكون اسم متجر ولا بند.
NOISE = ("فاتورة", "فواتير", "رقم الفاتورة", "تاريخ", "وقت", "كاشير", "الكاشير", "عميل",
         "شكرا", "شكرًا", "مرحبا", "اهلا", "receipt", "invoice", "date", "time", "cashier")

_ARABIC_LETTER = re.compile("[\u0621-\u064a]")
_DIGIT = re.compile(r"\d")
_LONG_NUMBER = re.compile(r"\d{6,}")

#: سطور فيها أرقام بس مش بنود: رقم الفاتورة، التليفون، التاريخ.
NOT_ITEMS = ("فاتوره", "رقم", "تاريخ", "وقت", "كاشير", "هاتف", "تليفون", "موبايل",
             "ضريبي", "سجل", "receipt", "invoice", "order", "tel", "phone", "date", "time")


def _letters(text: str) -> int:
    return len(_ARABIC_LETTER.findall(text))


def guess_store(lines) -> str:
    """اسم المتجر: أول سطر فيه حروف ومفيهوش أرقام ولا كلمة فاتورة."""
    for line in lines[:6]:
        key = normalize_for_match(line)
        if _DIGIT.search(line) or _letters(line) < 3:
            continue
        if any(noise in key for noise in (normalize_for_match(word) for word in NOISE)):
            continue
        if is_total_line(line):
            continue
        return line
    return None


def guess_items(lines) -> list:
    """البنود: سطر فيه كلام وبعده مبلغ، ومش سطر إجمالي ولا ضريبة."""
    items = []
    for line in lines:
        if is_total_line(line) or is_tax_line(line):
            continue
        if find_date(line) or not _DIGIT.search(line):
            continue
        key = normalize_for_match(line)
        if any(word in key for word in NOT_ITEMS) or _LONG_NUMBER.search(line):
            continue
        amounts = find_amounts(line)
        if not amounts:
            continue
        # آخر رقم في السطر هو المبلغ، واللي قبله ممكن يكون كمية أو سعر وحدة.
        name = re.split(r"\d", line)[0]
        name = re.sub(r"[\.\-–—_=:،,]+$", "", name).strip()
        if _letters(name) < 2:
            continue
        items.append({"name": name, "amount": amounts[-1], "line": line})
    return items


def parse_receipt(text: str) -> dict:
    """الناتج: متجر، تاريخ، وقت، إجمالي، عملة، بنود، وتحذيرات."""
    lines = clean_lines(text)
    warnings = []

    store = guess_store(lines)
    if not store:
        warnings.append("اسم المتجر مش واضح")

    date = find_date(text)
    if not date:
        warnings.append("مفيش تاريخ واضح في الفاتورة")

    total = find_total(lines)
    if total["amount"] is None:
        warnings.append("مفيش إجمالي ولا أي مبلغ في الفاتورة")
    elif total["source"] == "max":
        warnings.append("مفيش سطر إجمالي واضح، خدنا أكبر مبلغ في الفاتورة")

    currency = detect_currency(text)
    if not currency:
        warnings.append("العملة مش مكتوبة")

    items = guess_items(lines)
    if not items:
        warnings.append("مفيش بنود واضحة")

    tax_amount = None
    for line in lines:
        if is_tax_line(line):
            amounts = find_amounts(line)
            if amounts:
                tax_amount = amounts[-1]

    total_amount = total["amount"]
    items_sum = sum((item["amount"] for item in items), Decimal("0")) if items else None
    if total_amount is not None and items_sum is not None:
        expected = items_sum + (tax_amount or Decimal("0"))
        if (total_amount - expected).copy_abs() > Decimal("0.05"):
            warnings.append(f"مجموع البنود {expected} مختلف عن الإجمالي {total_amount}")

    return {
        "store": store,
        "date": date["iso"] if date else None,
        "date_raw": date["raw"] if date else None,
        "time": find_time(text),
        "total": total_amount,
        "currency": currency,
        "total_source": total["source"],
        "total_line": total["line"],
        "items": items,
        "items_sum": items_sum,
        "tax": tax_amount,
        "warnings": warnings,
    }
