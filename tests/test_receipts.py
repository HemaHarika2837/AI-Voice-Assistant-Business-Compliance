from datetime import date, timedelta
from decimal import Decimal

import pytest

from compliance_assistant.exceptions import ValidationError
from compliance_assistant.services.receipt_service import validate_receipt_file

from .conftest import JPG_BYTES, PDF_BYTES, PNG_BYTES

MB = 1024 * 1024


# ----------------------------------------------------------- file validation
@pytest.mark.parametrize("name,data,mime", [("bill.png", PNG_BYTES, "image/png"),
                                            ("bill.JPG", JPG_BYTES, "image/jpeg"),
                                            ("bill.jpeg", JPG_BYTES, "image/jpeg"),
                                            ("invoice.pdf", PDF_BYTES, "application/pdf")])
def test_valid_files_accepted(name, data, mime):
    check = validate_receipt_file(name, data, MB)
    assert check.mime_type == mime and check.size == len(data)


def test_rejects_disallowed_extension():
    with pytest.raises(ValidationError, match="Unsupported file type"):
        validate_receipt_file("malware.exe", b"MZ\x90\x00", MB)


def test_rejects_renamed_file_with_wrong_signature():
    with pytest.raises(ValidationError, match="does not match"):
        validate_receipt_file("fake.pdf", b"MZ\x90\x00 this is an exe", MB)


def test_rejects_oversized_file():
    with pytest.raises(ValidationError, match="too large"):
        validate_receipt_file("big.png", PNG_BYTES + b"\x00" * MB, MB)


def test_rejects_empty_file():
    with pytest.raises(ValidationError, match="empty"):
        validate_receipt_file("empty.pdf", b"", MB)


def test_path_traversal_name_is_sanitised():
    check = validate_receipt_file("../../etc/passwd.pdf", PDF_BYTES, MB)
    assert "/" not in check.safe_name and ".." not in check.safe_name.replace("passwd.pdf", "")


# ----------------------------------------------------------- receipt CRUD
def test_add_receipt_with_file_stores_uuid_named_copy(app):
    r = app.receipts.add(vendor_name="Stationers", receipt_date="2025-05-10", amount="1180", gst_amount="180",
                         category="Office Supplies", notes="pens", file_name="../bill.png", file_bytes=PNG_BYTES)
    assert r.amount == Decimal("1180.00") and r.gst_amount == Decimal("180.00")
    assert r.original_filename == "bill.png"
    assert r.stored_filename.endswith(".png") and len(r.stored_filename) == 36
    path = app.receipts.file_path(r)
    assert path.parent == app.settings.upload_dir.resolve()
    assert app.receipts.read_file(r) == PNG_BYTES
    assert r.is_image


def test_add_receipt_without_file(app):
    r = app.receipts.add(vendor_name="Landlord", receipt_date=date(2025, 1, 1), amount=20000, category="Rent")
    assert not r.has_file and app.receipts.read_file(r) is None


@pytest.mark.parametrize("kwargs,message", [
    (dict(vendor_name="", amount=10), "Vendor"),
    (dict(vendor_name="V", amount=0), "greater than zero"),
    (dict(vendor_name="V", amount=100, gst_amount=200), "GST amount"),
    (dict(vendor_name="V", amount=100, category="Bribes"), "Category"),
    (dict(vendor_name="V", amount=100, receipt_date=date.today() + timedelta(days=2)), "future"),
])
def test_add_receipt_validation(app, kwargs, message):
    payload = dict(receipt_date="2025-01-01", category="Rent")
    payload.update(kwargs)
    with pytest.raises(ValidationError, match=message):
        app.receipts.add(**payload)


def test_invalid_file_leaves_no_record_or_file(app):
    with pytest.raises(ValidationError):
        app.receipts.add(vendor_name="V", receipt_date="2025-01-01", amount=10, category="Rent",
                         file_name="x.pdf", file_bytes=b"not a pdf")
    assert app.receipts.totals()["count"] == 0
    assert not any(app.settings.upload_dir.iterdir())


def test_delete_removes_record_and_file(app):
    r = app.receipts.add(vendor_name="V", receipt_date="2025-01-01", amount=10, category="Rent",
                         file_name="r.pdf", file_bytes=PDF_BYTES)
    path = app.receipts.file_path(r)
    app.receipts.delete(r.id)
    assert not path.exists()
    assert app.receipts.totals()["count"] == 0


# ----------------------------------------------------------- search & analytics
@pytest.fixture
def seeded(app):
    data = [("Sharma Stationers", "2025-01-05", 500, "Office Supplies", "printer paper"),
            ("City Rentals", "2025-01-01", 20000, "Rent", None),
            ("City Rentals", "2025-02-01", 20000, "Rent", None),
            ("Fast Cabs", "2025-02-14", 750, "Travel", "client visit")]
    for vendor, d, amt, cat, notes in data:
        app.receipts.add(vendor_name=vendor, receipt_date=d, amount=amt, category=cat, notes=notes)
    return app


def test_search_by_text_category_date_and_amount(seeded):
    rs = seeded.receipts
    assert {r.vendor_name for r in rs.search(text="city")} == {"City Rentals"}
    assert [r.vendor_name for r in rs.search(text="CLIENT")] == ["Fast Cabs"]  # matches notes, case-insensitive
    assert len(rs.search(categories=["Rent", "Travel"])) == 3
    assert len(rs.search(start_date=date(2025, 2, 1), end_date=date(2025, 2, 28))) == 2
    assert len(rs.search(min_amount=700, max_amount=1000)) == 1
    assert [r.receipt_date for r in rs.search()] == sorted([r.receipt_date for r in rs.search()], reverse=True)
    with pytest.raises(ValidationError):
        rs.search(start_date=date(2025, 3, 1), end_date=date(2025, 1, 1))


def test_search_is_sql_injection_safe(seeded):
    assert seeded.receipts.search(text="' OR 1=1 --") == []
    assert seeded.receipts.totals()["count"] == 4


def test_totals_and_summaries(seeded):
    rs = seeded.receipts
    totals = rs.totals()
    assert totals["count"] == 4 and totals["amount"] == Decimal("41250.00")
    by_cat = rs.category_summary()
    assert by_cat.iloc[0]["Category"] == "Rent" and by_cat.iloc[0]["Amount"] == 40000
    monthly = rs.monthly_summary(3, today=date(2025, 3, 10))
    assert list(monthly["Month"]) == ["Jan 2025", "Feb 2025", "Mar 2025"]
    assert list(monthly["Amount"]) == [20500.0, 20750.0, 0.0]


def test_dataframe_conversion_handles_empty(app):
    df = app.receipts.to_dataframe([])
    assert df.empty and "Vendor" in df.columns
    assert app.receipts.category_summary().empty
