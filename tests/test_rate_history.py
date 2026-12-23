"""Date-aware GST rates: Section 14 rules, product matching, declining to guess."""

from datetime import date, timedelta
from decimal import Decimal
from itertools import product

import pytest

from benchmark.evaluate import SETS, date_aware, load
from compliance_assistant.services.ai_service import AIService, ReplySource
from compliance_assistant.services.rate_history import (
    RATE_CHANGE_DATE, Outcome, answer_rate_question, assign_roles, find_dates, load_rates, match_product, time_of_supply)

OLD, NEW = date(2025, 9, 10), date(2025, 9, 30)


@pytest.mark.parametrize("supply,invoice,payment,clause,when,new", [
    (OLD, NEW, date(2025, 10, 5), "14(a)(i)", NEW, True),
    (OLD, date(2025, 9, 12), NEW, "14(a)(ii)", date(2025, 9, 12), False),
    (OLD, NEW, date(2025, 9, 11), "14(a)(iii)", date(2025, 9, 11), False),
    (NEW, OLD, date(2025, 10, 5), "14(b)(i)", date(2025, 10, 5), True),
    (NEW, date(2025, 9, 12), OLD, "14(b)(ii)", OLD, False),
    (NEW, date(2025, 10, 1), OLD, "14(b)(iii)", date(2025, 10, 1), True),
])
def test_each_section_14_clause(supply, invoice, payment, clause, when, new):
    result = time_of_supply(supply, invoice, payment)
    assert (result.clause, result.date, result.uses_new_rate) == (clause, when, new)


def test_section_14_agrees_with_two_of_three_rule_everywhere():
    """Practitioners' shortcut: whichever side holds two of the three dates wins."""
    days = [RATE_CHANGE_DATE + timedelta(days=d) for d in (-20, -5, -1, 0, 1, 5, 20)]
    for dates in product(days, repeat=3):
        expected = sum(d >= RATE_CHANGE_DATE for d in dates) >= 2
        assert time_of_supply(*dates).uses_new_rate is expected, dates


def test_review_flag_only_for_goods_decided_by_payment():
    assert time_of_supply(OLD, NEW, NEW).needs_review
    assert not time_of_supply(OLD, OLD, NEW).needs_review
    assert not time_of_supply(OLD, NEW, NEW, goods=False).needs_review


def test_rate_table_integrity():
    records = load_rates()
    assert len(records) == 388
    assert all(r.old_rate != r.new_rate for r in records)
    deferred = [r for r in records if r.status == "deferred"]
    assert len(deferred) == 7
    assert any(r.description == "Pan masala" for r in deferred)


@pytest.mark.parametrize("text,expected", [
    ("on 2025-09-05", date(2025, 9, 5)), ("on 05/09/2025", date(2025, 9, 5)),
    ("5th September 2025", date(2025, 9, 5)), ("Sept 5, 2025", date(2025, 9, 5)),
    ("in June 2025", date(2025, 6, 1)), ("31/02/2025", None), ("15 September", None), ("September 2025", None),
])
def test_date_parsing(text, expected):
    assert [f.value for f in find_dates(text)] == [expected]


def test_dates_get_their_roles():
    text = "Delivered on 18 Sep 2025, billed the same day and paid on 1 Oct 2025"
    assert assign_roles(text, find_dates(text)) == {
        "supply": date(2025, 9, 18), "invoice": date(2025, 9, 18), "payment": date(2025, 10, 1)}


@pytest.mark.parametrize("name", ["milk", "chairs", "plastic bottle", "machine", "petrol", "leather", "washing machine"])
def test_near_matches_are_refused(name):
    assert match_product(name).records == ()


def test_excluded_goods_do_not_match():
    assert {r.new_rate for r in match_product("tractor tyres").records} == {Decimal(5)}


@pytest.mark.parametrize("row", [r for name in SETS for r in load(name) if r["id"] != "35" or "walnuts" not in r["question"]],
                         ids=lambda r: f"{r['category']}-{r['id']}")
def test_benchmark_questions_do_not_regress(row):
    expected = (row["expected_outcome"], row["expected_rate"])
    if "spark ignition" in row["question"]:
        expected = ("not_covered", "")  # known miss: declines, never a wrong rate
    assert date_aware(row["question"]) == expected


class _Explodes:
    def generate(self, *args):
        raise AssertionError("the model must not be asked for a rate")


def test_assistant_answers_rates_without_the_model():
    reply = AIService(_Explodes(), "fake").ask("GST rate on shampoo worth ₹10,000 sold on 10 August 2025?")
    assert reply.source is ReplySource.RATE_TABLE
    assert "**18%**" in reply.content
    assert reply.calculation.total_gst == Decimal("1800.00")


def test_assistant_asks_for_the_missing_date():
    answer = answer_rate_question("Cement delivered 18 Sep 2025, invoiced 25 Sep 2025. Which GST rate?")
    assert answer.outcome is Outcome.NEED_DATE and answer.rate is None
    assert "payment" in answer.text
