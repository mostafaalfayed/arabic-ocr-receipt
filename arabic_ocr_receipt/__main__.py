"""سطر الأوامر: من نص فاتورة إلى JSON."""

from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal

from .normalize import clean_lines
from .receipt import parse_receipt


def _json_ready(value):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        return {key: _json_ready(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_ready(item) for item in value]
    return value


def _read(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    with open(path, encoding="utf-8-sig") as handle:
        return handle.read()


def _print_human(result: dict) -> None:
    print(f"المتجر   : {result['store'] or '—'}")
    print(f"التاريخ  : {result['date'] or '—'}" + (f"  ({result['date_raw']})" if result["date_raw"] else ""))
    print(f"الوقت    : {result['time'] or '—'}")
    total = result["total"]
    print(f"الإجمالي : {total if total is not None else '—'} {result['currency'] or ''}".rstrip())
    if result["tax"] is not None:
        print(f"الضريبة  : {result['tax']}")
    if result["items"]:
        print("البنود   :")
        for item in result["items"]:
            print(f"  - {item['name']}: {item['amount']}")
    for warning in result["warnings"]:
        print(f"تنبيه    : {warning}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="arabic_ocr_receipt",
        description="يقرأ نص فاتورة خارج من OCR عربي ويطلّع المتجر والتاريخ والإجمالي والبنود",
    )
    parser.add_argument("path", help="ملف نص الفاتورة، أو - للقراءة من stdin")
    parser.add_argument("--json", action="store_true", help="اطبع JSON")
    parser.add_argument("--clean", action="store_true", help="اطبع النص بعد التنظيف بس")
    args = parser.parse_args(argv)

    try:
        text = _read(args.path)
    except OSError as error:
        print(f"مش قادر أقرأ الملف: {error}", file=sys.stderr)
        return 2

    if args.clean:
        print("\n".join(clean_lines(text)))
        return 0

    result = parse_receipt(text)
    if args.json:
        print(json.dumps(_json_ready(result), ensure_ascii=False, indent=2))
    else:
        _print_human(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
