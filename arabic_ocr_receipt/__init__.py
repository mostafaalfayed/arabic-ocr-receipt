"""قراءة فاتورة عربية خارج من OCR وتحويلها لبيانات منظمة."""

from .amounts import detect_currency, find_amounts, find_total, parse_amount
from .dates import find_date, find_dates, find_time
from .normalize import clean, clean_lines, normalize_for_match, to_ascii_digits
from .receipt import parse_receipt

__version__ = "1.0.0"
__all__ = [
    "clean",
    "clean_lines",
    "detect_currency",
    "find_amounts",
    "find_date",
    "find_dates",
    "find_time",
    "find_total",
    "normalize_for_match",
    "parse_amount",
    "parse_receipt",
    "to_ascii_digits",
]
