#!/usr/bin/env python3
"""Block UAE mobile numbers from being committed to this public repo.

Usage: check_private_data.py FILE...
Prints where each number is, never the number itself. Exits 1 if any are found.
"""

import re
import sys
from pathlib import Path

GAP = r"[\s().\-\u2010-\u2015]{0,3}"
UAE_MOBILE = re.compile(
    r"(?<!\d)(?<!\d\.)"  # not inside a longer number or after a decimal point
    rf"(?:(?:\+|00)?971{GAP}(?:0{GAP})?|0)"
    rf"5[024568](?:{GAP}\d){{7}}"
    r"(?!\d)"
)
ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "0123456789" * 2)


def find_phone_numbers(text: str) -> list[str]:
    return UAE_MOBILE.findall(text.translate(ARABIC_DIGITS))


def main(argv: list[str]) -> int:
    found = False
    for name in argv:
        try:
            lines = Path(name).read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            continue  # binary file
        for number, line in enumerate(lines, start=1):
            if find_phone_numbers(line):
                found = True
                print(f"{name}:{number}: looks like a UAE mobile number")
    return int(found)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
