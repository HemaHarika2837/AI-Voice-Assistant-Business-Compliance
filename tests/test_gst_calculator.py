from decimal import Decimal

import pytest

from compliance_assistant.exceptions import ValidationError
from compliance_assistant.services.gst_calculator import (
    PriceMode,
    TransactionType,
    calculate_gst,
    calculate_invoice,
    format_inr,
    parse_calculation_request,
)

D = Decimal


def test_intra_state_exclusive_splits_cgst_sgst():
    r = calculate_gst(10000, 18, TransactionType.INTRA_STATE, PriceMode.EXCLUSIVE)
    assert r.taxable_value == D("10000.00")
    assert r.cgst == D("900.00")
    assert r.sgst == D("900.00")
    assert r.igst == D("0.00")
    assert r.total_gst == D("1800.00")
    assert r.invoice_total == D("11800.00")
    assert r.cgst_rate == D("9")


def test_inter_state_exclusive_uses_igst_only():
    r = calculate_gst("10000", "18", "inter_state", "exclusive")
    assert r.igst == D("1800.00")
    assert r.cgst == r.sgst == D("0.00")
    assert r.invoice_total == D("11800.00")


def test_inclusive_back_calculates_taxable_value():
    r = calculate_gst(11800, 18, TransactionType.INTRA_STATE, PriceMode.INCLUSIVE)
    assert r.taxable_value == D("10000.00")
    assert r.total_gst == D("1800.00")
    assert r.cgst + r.sgst == r.total_gst
    assert r.invoice_total == D("11800.00")


def test_inclusive_rounding_keeps_components_consistent():
    r = calculate_gst(999, 18, TransactionType.INTRA_STATE, PriceMode.INCLUSIVE)
    assert r.taxable_value == D("846.61")  # 999 * 100 / 118 = 846.6101...
    assert r.total_gst == D("152.39")
    assert r.cgst + r.sgst == r.total_gst
    assert r.taxable_value + r.total_gst == r.invoice_total == D("999.00")


def test_half_up_rounding_on_odd_paise():
    # 333.33 * 5% / 2 = 8.33325 -> 8.33 each
    r = calculate_gst("333.33", 5, TransactionType.INTRA_STATE)
    assert r.cgst == D("8.33") and r.sgst == D("8.33")
    # 0.05 @ 18% inter-state = 0.009 -> 0.01 (half-up)
    assert calculate_gst("0.05", 18, TransactionType.INTER_STATE).igst == D("0.01")


@pytest.mark.parametrize("rate,expected_total", [(0, "1000.00"), (5, "1050.00"), (12, "1120.00"),
                                                 (28, "1280.00"), (40, "1400.00"), ("0.25", "1002.50")])
def test_rate_slabs(rate, expected_total):
    assert calculate_gst(1000, rate).invoice_total == D(expected_total)


def test_float_input_has_no_binary_artifacts():
    r = calculate_gst(0.1 + 0.2, 18, TransactionType.INTER_STATE)
    assert r.taxable_value == D("0.30")


@pytest.mark.parametrize("amount,rate", [(-1, 18), ("abc", 18), (100, -5), (100, 101), (None, 18), ("", 18)])
def test_invalid_inputs_raise_validation_error(amount, rate):
    with pytest.raises(ValidationError):
        calculate_gst(amount, rate)


def test_invoice_totals_are_sum_of_lines():
    inv = calculate_invoice([(25000, 18), (2998, 18), (1600, 5)], TransactionType.INTRA_STATE)
    assert len(inv.lines) == 3
    assert inv.taxable_value == D("29598.00")
    assert inv.total_gst == D("4500.00") + D("539.64") + D("80.00")
    assert inv.invoice_total == inv.taxable_value + inv.total_gst
    assert inv.cgst == inv.sgst


@pytest.mark.parametrize("value,expected", [(0, "0.00"), (999, "999.00"), (1000, "1,000.00"),
                                            (123456.7, "1,23,456.70"), (12345678.9, "1,23,45,678.90")])
def test_indian_number_format(value, expected):
    assert format_inr(value) == expected


def test_parse_calculation_request_basic():
    req = parse_calculation_request("Calculate 18% GST on 25,000")
    assert req.amount == D("25000") and req.rate == D("18")
    assert req.transaction_type is TransactionType.INTRA_STATE
    assert req.price_mode is PriceMode.EXCLUSIVE


def test_parse_calculation_request_inter_state_inclusive_lakh():
    req = parse_calculation_request("How much IGST is in 1.5 lakh at 5% inclusive?")
    assert req.amount == D("150000")
    assert req.transaction_type is TransactionType.INTER_STATE
    assert req.price_mode is PriceMode.INCLUSIVE


@pytest.mark.parametrize("text", ["What is GST?", "Explain the 18% slab", "calculate my rent", ""])
def test_non_calculation_questions_return_none(text):
    assert parse_calculation_request(text) is None
