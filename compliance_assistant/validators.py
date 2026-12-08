"""Reusable input validation helpers.

All money values are handled as ``Decimal`` and stored as integer paise so we
never accumulate binary floating-point errors in financial data.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Iterable

from .exceptions import ValidationError

TWO_PLACES = Decimal("0.01")
MAX_AMOUNT = Decimal("1000000000000")  # 1 lakh crore - a sanity ceiling

# GST state codes (first two digits of a GSTIN).
GST_STATE_CODES: dict[str, str] = {
    "01": "Jammu and Kashmir", "02": "Himachal Pradesh", "03": "Punjab",
    "04": "Chandigarh", "05": "Uttarakhand", "06": "Haryana", "07": "Delhi",
    "08": "Rajasthan", "09": "Uttar Pradesh", "10": "Bihar", "11": "Sikkim",
    "12": "Arunachal Pradesh", "13": "Nagaland", "14": "Manipur", "15": "Mizoram",
    "16": "Tripura", "17": "Meghalaya", "18": "Assam", "19": "West Bengal",
    "20": "Jharkhand", "21": "Odisha", "22": "Chhattisgarh", "23": "Madhya Pradesh",
    "24": "Gujarat", "26": "Dadra and Nagar Haveli and Daman and Diu",
    "27": "Maharashtra", "29": "Karnataka", "30": "Goa", "31": "Lakshadweep",
    "32": "Kerala", "33": "Tamil Nadu", "34": "Puducherry",
    "35": "Andaman and Nicobar Islands", "36": "Telangana", "37": "Andhra Pradesh",
    "38": "Ladakh", "97": "Other Territory",
}
INDIAN_STATES = sorted(GST_STATE_CODES.values())

_GSTIN_PATTERN = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
_GSTIN_CHARSET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def round_money(value: Decimal) -> Decimal:
    """Round half-up to 2 decimal places (standard commercial rounding)."""
    return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def parse_amount(value: object, field: str = "Amount", allow_zero: bool = True) -> Decimal:
    """Convert user input (str/int/float/Decimal) into a validated non-negative Decimal."""
    if value is None or (isinstance(value, str) and not value.strip()):
        raise ValidationError(f"{field} is required.")
    if isinstance(value, bool):
        raise ValidationError(f"{field} must be a number.")
    try:
        if isinstance(value, str):
            cleaned = value.strip().replace(",", "").replace("₹", "").strip()
            amount = Decimal(cleaned)
        elif isinstance(value, float):
            amount = Decimal(str(value))  # avoid binary float artefacts
        else:
            amount = Decimal(value)  # type: ignore[arg-type]
    except (InvalidOperation, TypeError, ValueError):
        raise ValidationError(f"{field} must be a valid number.") from None
    if not amount.is_finite():
        raise ValidationError(f"{field} must be a finite number.")
    if amount < 0:
        raise ValidationError(f"{field} cannot be negative.")
    if not allow_zero and amount == 0:
        raise ValidationError(f"{field} must be greater than zero.")
    if amount > MAX_AMOUNT:
        raise ValidationError(f"{field} is unrealistically large.")
    return amount


def parse_rate(value: object) -> Decimal:
    """Validate a GST percentage between 0 and 100."""
    rate = parse_amount(value, field="GST rate")
    if rate > 100:
        raise ValidationError("GST rate cannot exceed 100%.")
    return rate


def to_paise(amount: Decimal) -> int:
    return int(round_money(amount) * 100)


def from_paise(paise: int | None) -> Decimal:
    return (Decimal(paise or 0) / 100).quantize(TWO_PLACES)


def clean_text(
    value: object, field: str, *, required: bool = True, max_length: int = 200
) -> str | None:
    """Trim text, collapse whitespace, enforce presence and length."""
    text = "" if value is None else " ".join(str(value).split())
    if not text:
        if required:
            raise ValidationError(f"{field} is required.")
        return None
    if len(text) > max_length:
        raise ValidationError(f"{field} must be at most {max_length} characters.")
    return text


def clean_multiline(value: object, field: str, max_length: int = 1000) -> str | None:
    text = "" if value is None else str(value).strip()
    if not text:
        return None
    if len(text) > max_length:
        raise ValidationError(f"{field} must be at most {max_length} characters.")
    return text


def parse_date(value: object, field: str = "Date") -> date:
    """Accept ``date``/``datetime`` objects or ISO ``YYYY-MM-DD`` strings."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str) and value.strip():
        try:
            return date.fromisoformat(value.strip()[:10])
        except ValueError:
            pass
    raise ValidationError(f"{field} must be a valid date (YYYY-MM-DD).")


def validate_choice(value: object, allowed: Iterable[str], field: str) -> str:
    options = list(allowed)
    if value not in options:
        raise ValidationError(f"{field} must be one of: {', '.join(options)}.")
    return str(value)


def gstin_check_digit(first_14: str) -> str:
    """Compute the GSTIN checksum character (modulus-36 algorithm used by GSTN)."""
    total = 0
    for index, char in enumerate(first_14):
        product = _GSTIN_CHARSET.index(char) * (1 if index % 2 == 0 else 2)
        total += product // 36 + product % 36
    return _GSTIN_CHARSET[(36 - total % 36) % 36]


def validate_gstin(value: object, *, required: bool = False) -> str | None:
    """Validate a 15-character GSTIN: format, state code and checksum."""
    text = "" if value is None else str(value).strip().upper()
    if not text:
        if required:
            raise ValidationError("GSTIN is required.")
        return None
    if not _GSTIN_PATTERN.match(text):
        raise ValidationError(
            "GSTIN must be 15 characters: 2-digit state code, 10-character PAN, "
            "entity number, 'Z' and a check character."
        )
    if text[:2] not in GST_STATE_CODES:
        raise ValidationError(f"GSTIN state code '{text[:2]}' is not a valid GST state code.")
    if gstin_check_digit(text[:14]) != text[14]:
        raise ValidationError("GSTIN check character is invalid - please re-check the number.")
    return text


def validate_email(value: object) -> str | None:
    text = "" if value is None else str(value).strip()
    if not text:
        return None
    if len(text) > 254 or not _EMAIL_PATTERN.match(text):
        raise ValidationError("Email address is not valid.")
    return text
