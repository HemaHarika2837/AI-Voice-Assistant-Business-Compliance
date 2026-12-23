"""Compare the date-aware engine with simpler approaches.

Usage:  python benchmark/evaluate.py      (offline, no API key, a few seconds)

Systems, all sharing the same rate table and product matcher:
  current_only  always answers with today's rate (what a static knowledge base does)
  invoice_date  picks the version from the invoice date, or the only date given
  date_aware    the shipped engine: Section 14, and declines when facts are missing
"""

from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from compliance_assistant.services.rate_history import (  # noqa: E402
    RATE_CHANGE_DATE, answer_rate_question, assign_roles, find_dates, load_rates, match_product)

SETS = ("heldout_questions.csv", "challenge_questions.csv")
RATE_CATEGORIES = ("old_period", "new_period", "section14")


def _product(question):
    for found in reversed(find_dates(question)):
        question = question[:found.start] + " " + question[found.end:]
    records = match_product(question).records
    return records[0] if records else None


def current_only(question):
    record = _product(question)
    return ("answered", str(record.new_rate)) if record else ("none", "")


def invoice_date(question):
    record, dates = _product(question), find_dates(question)
    if record is None:
        return "none", ""
    known = [f.value for f in dates if f.value]
    if not known:
        return "answered", str(record.new_rate)
    when = assign_roles(question, dates).get("invoice", known[0])
    return "answered", str(record.new_rate if when >= RATE_CHANGE_DATE else record.old_rate)


def date_aware(question):
    answer = answer_rate_question(question)
    if answer is None:
        return "none", ""
    return answer.outcome.value, "" if answer.rate is None else str(answer.rate)


SYSTEMS = {"current_only": current_only, "invoice_date": invoice_date, "date_aware": date_aware}


def load(name):
    with (ROOT / "benchmark" / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def score_rates(rows, system):
    """Rate questions with one right answer: (correct, wrong rate, declined)."""
    correct = wrong = declined = 0
    for row in rows:
        _, rate = system(row["question"])
        if rate == row["expected_rate"]:
            correct += 1
        elif rate:
            wrong += 1
        else:
            declined += 1
    return correct, wrong, declined


def matcher_coverage():
    """Ask for every row by the opening words of its official description."""
    right = wrong = missed = 0
    rows = [r for r in load_rates() if r.status == "changed"]
    for record in rows:
        name = re.split(r"[,;:(\[]", record.description)[0]
        found = match_product(name).records
        if not found:
            missed += 1
        elif {(r.old_rate, r.new_rate) for r in found} == {(record.old_rate, record.new_rate)}:
            right += 1
        elif record in found:
            missed += 1  # ambiguous: the app asks which item is meant
        else:
            wrong += 1
    return len(rows), right, missed, wrong


def main():
    everything = []
    for name in SETS:
        rows = load(name)
        everything += rows
        exact = sum(date_aware(r["question"]) == (r["expected_outcome"], r["expected_rate"]) for r in rows)
        print(f"{name}: date_aware gives the expected outcome on {exact}/{len(rows)}")
        for r in rows:
            got = date_aware(r["question"])
            if got != (r["expected_outcome"], r["expected_rate"]):
                print(f"   miss #{r['id']}: expected {r['expected_outcome']} {r['expected_rate']}, got {got} - {r['question']}")

    print("\nRate questions with one right answer (correct / wrong rate / declined)")
    print(f"{'category':<14}{'n':>4}" + "".join(f"{s:>18}" for s in SYSTEMS))
    for category in RATE_CATEGORIES + ("all",):
        rows = [r for r in everything if r["expected_outcome"] == "answered" and category in (r["category"], "all")]
        cells = "".join(f"{'/'.join(map(str, score_rates(rows, s))):>18}" for s in SYSTEMS.values())
        print(f"{category:<14}{len(rows):>4}{cells}")

    unanswerable = [r for r in everything if r["category"] in ("insufficient", "not_covered")]
    print(f"\nQuestions that should not get a rate ({len(unanswerable)}): number given one anyway")
    for name, system in SYSTEMS.items():
        print(f"   {name:<14}{sum(bool(system(r['question'])[1]) for r in unanswerable)}")

    goods = (ROOT / "benchmark" / "unlisted_goods.txt").read_text(encoding="utf-8").split("\n")
    goods = [g.strip() for g in goods if g.strip()]
    print(f"\nEveryday goods that are not in the list ({len(goods)}): number given a rate anyway")
    for name, system in SYSTEMS.items():
        print(f"   {name:<14}{sum(bool(system(f'What was the GST rate on {g} sold on 10 August 2025?')[1]) for g in goods)}")

    total, right, missed, wrong = matcher_coverage()
    print(f"\nProduct matching over all {total} changed rows: {right} right rates, {missed} declined/ambiguous, {wrong} wrong")


if __name__ == "__main__":
    main()
