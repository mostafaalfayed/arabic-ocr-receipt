"""قراءة التواريخ من نص فاتورة عربي أو إنجليزي."""

from __future__ import annotations

import datetime as dt
import re

from .normalize import normalize_for_match, to_ascii_digits

MONTHS = {
    # مصري / خليجي
    "يناير": 1, "فبراير": 2, "مارس": 3, "ابريل": 4, "مايو": 5, "يونيو": 6,
    "يوليو": 7, "اغسطس": 8, "سبتمبر": 9, "اكتوبر": 10, "نوفمبر": 11, "ديسمبر": 12,
    # شامي
    "كانون الثاني": 1, "شباط": 2, "اذار": 3, "نيسان": 4, "ايار": 5, "حزيران": 6,
    "تموز": 7, "اب": 8, "ايلول": 9, "تشرين الاول": 10, "تشرين الثاني": 11, "كانون الاول": 12,
    # إنجليزي
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7, "aug": 8,
    "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}

def _month_pattern(name: str) -> str:
    """نمط بيقبل اختلاف الهمزات والياء والتاء المربوطة في اسم الشهر."""
    parts = []
    for char in name:
        if char == "ا":
            parts.append("[اأإآ]")
        elif char == "ي":
            parts.append("[يى]")
        elif char == "ه":
            parts.append("[هة]")
        else:
            parts.append(re.escape(char))
    return "".join(parts)


_MONTH_NAMES = "|".join(_month_pattern(name) for name in sorted(MONTHS, key=len, reverse=True))

_NUMERIC_YMD = re.compile(r"(?<!\d)(\d{4})[/\-.](\d{1,2})[/\-.](\d{1,2})(?!\d)")
_NUMERIC_DMY = re.compile(r"(?<!\d)(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})(?!\d)")
_NAMED = re.compile(rf"(?<!\d)(\d{{1,2}})\s+({_MONTH_NAMES})\s+(\d{{4}}|\d{{2}})(?!\d)", re.IGNORECASE)


def _build(year: int, month: int, day: int, raw: str, position: int):
    if year < 100:
        year += 2000
    try:
        value = dt.date(year, month, day)
    except ValueError:
        return None
    return {"date": value, "iso": value.isoformat(), "raw": raw, "position": position}


def find_dates(text: str) -> list:
    """كل التواريخ اللي في النص، مرتبة بترتيب ظهورها."""
    cleaned = to_ascii_digits(text)
    found = []
    taken = []

    def overlaps(start, end):
        return any(start < other_end and end > other_start for other_start, other_end in taken)

    for match in _NUMERIC_YMD.finditer(cleaned):
        if overlaps(match.start(), match.end()):
            continue
        item = _build(int(match.group(1)), int(match.group(2)), int(match.group(3)), match.group(0), match.start())
        if item:
            found.append(item)
            taken.append((match.start(), match.end()))

    for match in _NUMERIC_DMY.finditer(cleaned):
        if overlaps(match.start(), match.end()):
            continue
        item = _build(int(match.group(3)), int(match.group(2)), int(match.group(1)), match.group(0), match.start())
        if item:
            found.append(item)
            taken.append((match.start(), match.end()))

    for match in _NAMED.finditer(cleaned):
        if overlaps(match.start(), match.end()):
            continue
        month = MONTHS.get(normalize_for_match(match.group(2)))
        if not month:
            continue
        item = _build(int(match.group(3)), month, int(match.group(1)), match.group(0), match.start())
        if item:
            found.append(item)
            taken.append((match.start(), match.end()))

    found.sort(key=lambda item: item["position"])
    return found


def find_date(text: str):
    """أول تاريخ في النص، أو None."""
    dates = find_dates(text)
    return dates[0] if dates else None


def find_time(text: str):
    """أول وقت (ساعة:دقيقة) في النص بصيغة HH:MM، أو None."""
    match = re.search(r"(?<!\d)([01]?\d|2[0-3]):([0-5]\d)(?!\d)", to_ascii_digits(text))
    if not match:
        return None
    return f"{int(match.group(1)):02d}:{match.group(2)}"
