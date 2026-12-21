"""Mask contact details before text leaves this computer for Claude.

The browser does this first and can restore them. This is the second line of defence.
"""

import re

ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "0123456789" * 2)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
GAP = r"[\s().\-\u2010-\u2015]{0,3}"
PHONE = re.compile(
    rf"(?<![\d.,])(?:"
    rf"(?:\+|00)\d(?:{GAP}\d){{7,13}}"  # international
    rf"|971{GAP}\d(?:{GAP}\d){{7,8}}"
    rf"|0?5[024568](?:{GAP}\d){{7}}"  # UAE mobile, with or without the 0
    rf"|0[234679](?:{GAP}\d){{7}}"  # UAE landline
    rf")(?!\d)"
)


def mask_contacts(text: str) -> str:
    text = EMAIL.sub("[EMAIL]", text)
    # Arabic digits become one character each, so positions stay the same.
    pieces, end = [], 0
    for match in PHONE.finditer(text.translate(ARABIC_DIGITS)):
        pieces += [text[end : match.start()], "[PHONE]"]
        end = match.end()
    return "".join([*pieces, text[end:]])
