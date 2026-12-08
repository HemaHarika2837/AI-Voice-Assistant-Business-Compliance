"""Load clearly-labelled SAMPLE data for demos and screenshots.

Usage:  python scripts/seed_demo_data.py
Adds sample reminders and receipt records (no files) to the configured database.
Skips seeding if receipts already exist, so it never duplicates your data.
"""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from compliance_assistant.config import load_settings  # noqa: E402
from compliance_assistant.container import build_container  # noqa: E402
from compliance_assistant.services.ai_service import AIService  # noqa: E402


def main() -> None:
    app = build_container(load_settings(), ai=AIService())
    if app.receipts.totals()["count"]:
        print("Receipts already exist - skipping demo seed.")
        return
    today = date.today()

    def months_ago(n: int, day: int) -> date:
        y, m = today.year, today.month - n
        while m <= 0:
            m += 12
            y -= 1
        return min(date(y, m, day), today)

    receipts = [
        ("Sample: City Office Rentals", months_ago(5, 3), 18000, 2745.76, "Rent"),
        ("Sample: PowerGrid Electricity", months_ago(5, 12), 3200, 0, "Utilities"),
        ("Sample: Cloud Hosting Co.", months_ago(4, 8), 4720, 720, "Software & Subscriptions"),
        ("Sample: City Office Rentals", months_ago(4, 3), 18000, 2745.76, "Rent"),
        ("Sample: Stationery Mart", months_ago(3, 15), 1850, 282.20, "Office Supplies"),
        ("Sample: City Office Rentals", months_ago(3, 3), 18000, 2745.76, "Rent"),
        ("Sample: Rail & Air Travels", months_ago(2, 20), 7600, 361.90, "Travel"),
        ("Sample: City Office Rentals", months_ago(2, 3), 18000, 2745.76, "Rent"),
        ("Sample: Tech Hardware Store", months_ago(1, 9), 32450, 4950, "Equipment"),
        ("Sample: City Office Rentals", months_ago(1, 3), 18000, 2745.76, "Rent"),
        ("Sample: Social Ads Agency", months_ago(0, 1), 11800, 1800, "Marketing"),
    ]
    for vendor, when, amount, gst, category in receipts:
        app.receipts.add(vendor_name=vendor, receipt_date=when, amount=amount, gst_amount=gst,
                         category=category, notes="Demo record")

    reminders = [
        ("File GSTR-1 (sample)", today + timedelta(days=3), "GSTR-1", "High"),
        ("File GSTR-3B (sample)", today + timedelta(days=12), "GSTR-3B", "High"),
        ("Reconcile purchases with GSTR-2B (sample)", today + timedelta(days=6), "Other", "Medium"),
        ("Renew accounting software (sample)", today + timedelta(days=25), "Other", "Low"),
        ("Pay GST liability (sample)", today - timedelta(days=2), "GST Payment", "High"),
    ]
    for title, due, category, priority in reminders:
        app.reminders.create(title, due, category, priority, "Demo reminder - set real dates from gst.gov.in")
    done = app.reminders.create("File GSTR-1 for last period (sample)", today - timedelta(days=20), "GSTR-1", "High")
    app.reminders.mark_completed(done.id)
    print(f"Seeded {len(receipts)} sample receipts and {len(reminders) + 1} sample reminders.")


if __name__ == "__main__":
    main()
