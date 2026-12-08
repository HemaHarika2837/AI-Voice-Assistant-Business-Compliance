from datetime import date
from decimal import Decimal

import pytest

from compliance_assistant.exceptions import ValidationError
from compliance_assistant.validators import (
    clean_text,
    from_paise,
    parse_amount,
    parse_date,
    to_paise,
    validate_email,
    validate_gstin,
)


def test_parse_amount_accepts_rupee_formatting():
    assert parse_amount("₹1,23,456.50") == Decimal("123456.50")


@pytest.mark.parametrize("bad", ["-5", "12abc", float("nan"), True, "1e20"])
def test_parse_amount_rejects_bad_values(bad):
    with pytest.raises(ValidationError):
        parse_amount(bad)


def test_paise_round_trip():
    assert to_paise(Decimal("1234.565")) == 123457
    assert from_paise(123457) == Decimal("1234.57")


@pytest.mark.parametrize("gstin", ["27AAPFU0939F1ZV", "29AAGCB7383J1Z4", " 27aapfu0939f1zv "])
def test_valid_gstins(gstin):
    assert validate_gstin(gstin) == gstin.strip().upper()


@pytest.mark.parametrize("gstin", ["27AAPFU0939F1ZX",   # wrong checksum
                                   "99AAPFU0939F1ZV",   # invalid state code
                                   "27AAPFU0939F1Z",    # too short
                                   "27AAPFU0939F1AV"])  # 14th char must be Z
def test_invalid_gstins(gstin):
    with pytest.raises(ValidationError):
        validate_gstin(gstin)


def test_gstin_optional_when_blank():
    assert validate_gstin("") is None
    with pytest.raises(ValidationError):
        validate_gstin("", required=True)


def test_clean_text_trims_and_limits():
    assert clean_text("  Hello   world ", "Name") == "Hello world"
    with pytest.raises(ValidationError):
        clean_text("   ", "Name")
    with pytest.raises(ValidationError):
        clean_text("x" * 11, "Name", max_length=10)


def test_parse_date_variants():
    assert parse_date("2026-04-01") == date(2026, 4, 1)
    assert parse_date(date(2026, 1, 2)) == date(2026, 1, 2)
    with pytest.raises(ValidationError):
        parse_date("01/04/2026")


def test_email_validation():
    assert validate_email("owner@example.com") == "owner@example.com"
    assert validate_email("") is None
    with pytest.raises(ValidationError):
        validate_email("not-an-email")
