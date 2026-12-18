# SPDX-License-Identifier: MIT
"""Decimal money parsing/formatting, incl. Bengali digits.

Author: Abu Samet Ibna Haque
"""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

_BENGALI = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_STRIP = re.compile(r"(?i)(bdt|tk\.?|taka|৳|,|\s)")


def parse_money(value: str | int | float | Decimal | None) -> Decimal:
    """Parse '৳1,850', 'Tk 1,850.50', '১৮৫০', '' (-> 0) into a Decimal."""
    if value is None:
        return Decimal("0")
    if isinstance(value, Decimal):
        return value
    if isinstance(value, (int, float)):
        return Decimal(str(value))
    text = _STRIP.sub("", str(value).translate(_BENGALI))
    if text in ("", "-", "+"):
        return Decimal("0")
    try:
        return Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"cannot parse money value: {value!r}") from exc


def format_bdt(amount: Decimal) -> str:
    """Format as ৳1,850.00 / -৳120.00 (western grouping, 2 decimals)."""
    sign = "-" if amount < 0 else ""
    return f"{sign}৳{abs(amount):,.2f}"
