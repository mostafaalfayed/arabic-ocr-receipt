import datetime as dt
import unittest
from decimal import Decimal

from arabic_ocr_receipt import (
    clean,
    clean_lines,
    detect_currency,
    find_amounts,
    find_date,
    find_dates,
    find_time,
    find_total,
    normalize_for_match,
    parse_amount,
    parse_receipt,
    to_ascii_digits,
)
from arabic_ocr_receipt.normalize import (
    collapse_spaces,
    join_separated_letters,
    strip_bidi,
    strip_diacritics,
)

RECEIPT = """م ط ع م ال ب ر ك ة
فاتورة رقم ١٢٣٤
التاريخ ٢٩/١٢/٢٠٢٦   الوقت ٢٠:٤٥
كشري كبير        ٤٥٫٠٠
طاجن بطاطس       ٦٥٫٥٠
عصير ليمون       ٢٠٫٠٠
المجموع         ١٣٠٫٥٠
ضريبة ١٤٪       ١٨٫٢٧
الإجمالي        ١٤٨٫٧٧ ج.م
شكرًا لزيارتكم
"""


class DigitsTest(unittest.TestCase):
    def test_arabic_indic_digits(self):
        self.assertEqual(to_ascii_digits("١٢٣٤٥٦٧٨٩٠"), "1234567890")

    def test_extended_arabic_digits(self):
        self.assertEqual(to_ascii_digits("۴۵۶"), "456")

    def test_digits_inside_text(self):
        self.assertEqual(to_ascii_digits("الإجمالي ١٤٨٫٧٧ ج.م"), "الإجمالي 148٫77 ج.م")


class CleaningTest(unittest.TestCase):
    def test_strip_diacritics_and_tatweel(self):
        self.assertEqual(strip_diacritics("مَطْعَــم"), "مطعم")

    def test_strip_bidi_marks(self):
        self.assertEqual(strip_bidi("الإجمالي\u200f ١٤٨"), "الإجمالي ١٤٨")

    def test_join_separated_letters(self):
        self.assertEqual(join_separated_letters("م ط ع م ال ب ر ك ة"), "مطعم البركة")

    def test_join_separated_letters_keeps_words(self):
        self.assertEqual(join_separated_letters("شاي و قهوة"), "شاي و قهوة")

    def test_join_separated_letters_needs_three_letters(self):
        self.assertEqual(join_separated_letters("من هو في"), "من هو في")

    def test_collapse_spaces(self):
        self.assertEqual(collapse_spaces("  كشري   كبير  "), "كشري كبير")

    def test_clean_lines_drops_empty(self):
        self.assertEqual(clean_lines("أ\n\n ب  \n"), ["أ", "ب"])

    def test_clean_full_line(self):
        self.assertEqual(clean("ا ل إ ج م ا ل ي  ١٤٨"), "الإجمالي ١٤٨")


class NormalizeForMatchTest(unittest.TestCase):
    def test_unifies_letters(self):
        self.assertEqual(normalize_for_match("إجمالى فاتورة"), normalize_for_match("اجمالي فاتوره"))

    def test_unifies_digits(self):
        self.assertEqual(normalize_for_match("١٤٨"), "148")

    def test_lowercases_latin(self):
        self.assertEqual(normalize_for_match("Total 148"), "total 148")


class AmountTest(unittest.TestCase):
    def test_plain(self):
        self.assertEqual(parse_amount("1234.56"), Decimal("1234.56"))

    def test_arabic_decimal_separator(self):
        self.assertEqual(parse_amount("١٤٨٫٧٧"), Decimal("148.77"))

    def test_thousands_comma(self):
        self.assertEqual(parse_amount("1,234.56"), Decimal("1234.56"))

    def test_arabic_thousands(self):
        self.assertEqual(parse_amount("١٬٢٣٤٫٥٦"), Decimal("1234.56"))

    def test_currency_suffix(self):
        self.assertEqual(parse_amount("١٤٨٫٧٧ ج.م"), Decimal("148.77"))

    def test_space_thousands(self):
        self.assertEqual(parse_amount("1 234,50"), Decimal("1234.50"))

    def test_european_style(self):
        self.assertEqual(parse_amount("1.234,56"), Decimal("1234.56"))

    def test_decimal_comma_only(self):
        self.assertEqual(parse_amount("12,50"), Decimal("12.50"))

    def test_no_digits(self):
        self.assertIsNone(parse_amount("الإجمالي"))

    def test_none(self):
        self.assertIsNone(parse_amount(None))

    def test_find_amounts_in_line(self):
        self.assertEqual(find_amounts("كشري ٤٥٫٠٠ × ٢"), [Decimal("45.00"), Decimal("2")])

    def test_detect_currency_egp(self):
        self.assertEqual(detect_currency("الإجمالي ١٤٨٫٧٧ ج.م"), "EGP")

    def test_detect_currency_sar(self):
        self.assertEqual(detect_currency("Total 250 ريال"), "SAR")

    def test_detect_currency_none(self):
        self.assertIsNone(detect_currency("الإجمالي ١٤٨٫٧٧"))


class TotalTest(unittest.TestCase):
    def test_labelled_total(self):
        lines = clean_lines(RECEIPT)
        total = find_total(lines)
        self.assertEqual(total["amount"], Decimal("148.77"))
        self.assertEqual(total["source"], "label")

    def test_tax_line_is_not_total(self):
        lines = ["ضريبة ١٤٪ ١٨٫٢٧", "الإجمالي ١٤٨٫٧٧"]
        self.assertEqual(find_total(lines)["amount"], Decimal("148.77"))

    def test_magmoo_variant(self):
        self.assertEqual(find_total(["المجموع ١٣٠٫٥٠"])["amount"], Decimal("130.50"))

    def test_fallback_to_max(self):
        total = find_total(["كشري ٤٥", "طاجن ٦٥", "عصير ٢٠"])
        self.assertEqual(total["amount"], Decimal("65"))
        self.assertEqual(total["source"], "max")
        self.assertEqual(total["confidence"], "low")

    def test_no_amounts(self):
        total = find_total(["مطعم البركة", "شكرا لزيارتكم"])
        self.assertIsNone(total["amount"])
        self.assertEqual(total["source"], "none")


class DateTest(unittest.TestCase):
    def test_day_month_year(self):
        self.assertEqual(find_date("التاريخ ٢٩/١٢/٢٠٢٦")["date"], dt.date(2026, 12, 29))

    def test_iso_order(self):
        self.assertEqual(find_date("2026-12-29 20:45")["date"], dt.date(2026, 12, 29))

    def test_arabic_month_name(self):
        self.assertEqual(find_date("٢٩ ديسمبر ٢٠٢٦")["date"], dt.date(2026, 12, 29))

    def test_levantine_month_name(self):
        self.assertEqual(find_date("29 كانون الأول 2026")["date"], dt.date(2026, 12, 29))

    def test_english_month_name(self):
        self.assertEqual(find_date("29 Dec 2026")["date"], dt.date(2026, 12, 29))

    def test_two_digit_year(self):
        self.assertEqual(find_date("29/12/26")["date"], dt.date(2026, 12, 29))

    def test_invalid_date_rejected(self):
        self.assertIsNone(find_date("31/02/2026"))

    def test_multiple_dates_in_order(self):
        dates = find_dates("من 01/12/2026 إلى 29/12/2026")
        self.assertEqual([item["iso"] for item in dates], ["2026-12-01", "2026-12-29"])

    def test_time(self):
        self.assertEqual(find_time("الوقت ٢٠:٤٥"), "20:45")

    def test_no_time(self):
        self.assertIsNone(find_time("مطعم البركة"))


class ReceiptTest(unittest.TestCase):
    def test_full_receipt(self):
        result = parse_receipt(RECEIPT)
        self.assertEqual(result["store"], "مطعم البركة")
        self.assertEqual(result["date"], "2026-12-29")
        self.assertEqual(result["time"], "20:45")
        self.assertEqual(result["total"], Decimal("148.77"))
        self.assertEqual(result["currency"], "EGP")
        self.assertEqual(result["tax"], Decimal("18.27"))
        self.assertEqual([item["name"] for item in result["items"]], ["كشري كبير", "طاجن بطاطس", "عصير ليمون"])
        self.assertEqual(result["items_sum"], Decimal("130.50"))
        self.assertEqual(result["warnings"], [])

    def test_items_skip_invoice_number(self):
        result = parse_receipt(RECEIPT)
        self.assertNotIn("فاتورة رقم", [item["name"] for item in result["items"]])

    def test_store_skips_invoice_line(self):
        result = parse_receipt("فاتورة رقم ٥٥\nسوبر ماركت النور\nالإجمالي ٢٠٠")
        self.assertEqual(result["store"], "سوبر ماركت النور")

    def test_missing_total_warns(self):
        result = parse_receipt("مطعم البركة\nكشري ٤٥\nطاجن ٦٥")
        self.assertEqual(result["total"], Decimal("65"))
        self.assertEqual(result["total_source"], "max")
        self.assertTrue(any("أكبر مبلغ" in warning for warning in result["warnings"]))

    def test_mismatch_warns(self):
        result = parse_receipt("مطعم البركة\nكشري ٤٥\nالإجمالي ٩٠")
        self.assertTrue(any("مختلف عن الإجمالي" in warning for warning in result["warnings"]))

    def test_empty_text(self):
        result = parse_receipt("")
        self.assertIsNone(result["store"])
        self.assertIsNone(result["total"])
        self.assertTrue(result["warnings"])


if __name__ == "__main__":
    unittest.main()
