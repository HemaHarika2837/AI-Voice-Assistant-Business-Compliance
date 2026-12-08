"""Receipt management: validated uploads, metadata in SQLite, search and analytics.

Security notes
--------------
* Files are saved under a random UUID name - the user-supplied filename is
  never used as a path (prevents path traversal / overwrites).
* Extension **and** file signature ("magic bytes") must match an allowed type,
  so a renamed ``.exe`` cannot be stored as ``.pdf``.
* Size is capped by ``MAX_UPLOAD_MB``.
"""

from __future__ import annotations

import logging
import re
import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

import pandas as pd

from ..database import Database
from ..exceptions import NotFoundError, StorageError, ValidationError
from ..validators import (
    clean_multiline,
    clean_text,
    from_paise,
    parse_amount,
    parse_date,
    to_paise,
    validate_choice,
)
from .activity_service import ActivityService

logger = logging.getLogger(__name__)

RECEIPT_CATEGORIES = (
    "Office Supplies", "Rent", "Utilities", "Travel", "Meals & Entertainment",
    "Inventory / Raw Material", "Professional Fees", "Software & Subscriptions",
    "Equipment", "Marketing", "Logistics", "Other",
)

# extension -> (mime type, accepted leading signatures)
ALLOWED_FILE_TYPES: dict[str, tuple[str, tuple[bytes, ...]]] = {
    ".pdf": ("application/pdf", (b"%PDF-",)),
    ".png": ("image/png", (b"\x89PNG\r\n\x1a\n",)),
    ".jpg": ("image/jpeg", (b"\xff\xd8\xff",)),
    ".jpeg": ("image/jpeg", (b"\xff\xd8\xff",)),
}
_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._ -]+")


@dataclass(frozen=True)
class FileCheck:
    extension: str
    mime_type: str
    size: int
    safe_name: str


def validate_receipt_file(filename: str, data: bytes, max_bytes: int) -> FileCheck:
    """Validate an uploaded receipt's name, size and content signature."""
    if not filename:
        raise ValidationError("File name is missing.")
    if data is None or len(data) == 0:
        raise ValidationError("The uploaded file is empty.")
    if len(data) > max_bytes:
        raise ValidationError(
            f"File is too large ({len(data) / 1_048_576:.1f} MB). Maximum allowed is {max_bytes / 1_048_576:.0f} MB."
        )
    extension = Path(filename).suffix.lower()
    if extension not in ALLOWED_FILE_TYPES:
        allowed = ", ".join(sorted(e.lstrip(".").upper() for e in ALLOWED_FILE_TYPES))
        raise ValidationError(f"Unsupported file type '{extension or 'none'}'. Allowed: {allowed}.")
    mime, signatures = ALLOWED_FILE_TYPES[extension]
    if not any(data.startswith(sig) for sig in signatures):
        raise ValidationError("File content does not match its extension. The file may be corrupted or renamed.")
    safe_name = _SAFE_NAME_RE.sub("_", Path(filename).name)[:120] or f"receipt{extension}"
    return FileCheck(extension, mime, len(data), safe_name)


@dataclass(frozen=True)
class Receipt:
    id: int
    vendor_name: str
    receipt_date: date
    amount: Decimal
    gst_amount: Decimal
    category: str
    notes: str | None
    original_filename: str | None
    stored_filename: str | None
    file_size: int | None
    mime_type: str | None
    created_at: str

    @property
    def has_file(self) -> bool:
        return bool(self.stored_filename)

    @property
    def is_image(self) -> bool:
        return (self.mime_type or "").startswith("image/")


def _row_to_receipt(row) -> Receipt:
    d = dict(row)
    return Receipt(
        id=d["id"],
        vendor_name=d["vendor_name"],
        receipt_date=date.fromisoformat(d["receipt_date"]),
        amount=from_paise(d["amount_paise"]),
        gst_amount=from_paise(d["gst_paise"]),
        category=d["category"],
        notes=d["notes"],
        original_filename=d["original_filename"],
        stored_filename=d["stored_filename"],
        file_size=d["file_size"],
        mime_type=d["mime_type"],
        created_at=d["created_at"],
    )


class ReceiptService:
    def __init__(self, db: Database, business_id: int, upload_dir: Path, max_bytes: int, activity: ActivityService):
        self.db = db
        self.business_id = business_id
        self.upload_dir = Path(upload_dir)
        self.max_bytes = max_bytes
        self.activity = activity

    # --------------------------------------------------------------- create --
    def add(
        self,
        *,
        vendor_name: str,
        receipt_date: date | str,
        amount: object,
        category: str,
        gst_amount: object = 0,
        notes: str | None = None,
        file_name: str | None = None,
        file_bytes: bytes | None = None,
    ) -> Receipt:
        vendor = clean_text(vendor_name, "Vendor name", max_length=120)
        when = parse_date(receipt_date, "Receipt date")
        if when > date.today():
            raise ValidationError("Receipt date cannot be in the future.")
        total = parse_amount(amount, "Amount", allow_zero=False)
        gst = parse_amount(gst_amount if gst_amount not in (None, "") else 0, "GST amount")
        if gst > total:
            raise ValidationError("GST amount cannot be more than the receipt total.")
        category = validate_choice(category, RECEIPT_CATEGORIES, "Category")
        notes = clean_multiline(notes, "Notes", max_length=500)

        check: FileCheck | None = None
        stored_name: str | None = None
        if file_bytes is not None or file_name:
            check = validate_receipt_file(file_name or "", file_bytes or b"", self.max_bytes)
            stored_name = f"{uuid.uuid4().hex}{check.extension}"
            try:
                self.upload_dir.mkdir(parents=True, exist_ok=True)
                (self.upload_dir / stored_name).write_bytes(file_bytes or b"")
            except OSError as exc:
                logger.exception("Failed to save receipt file")
                raise StorageError("Could not save the uploaded file.") from exc

        try:
            with self.db.connect() as conn:
                cur = conn.execute(
                    "INSERT INTO receipts (business_id, vendor_name, receipt_date, amount_paise, gst_paise, "
                    "category, notes, original_filename, stored_filename, file_size, mime_type) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        self.business_id, vendor, when.isoformat(), to_paise(total), to_paise(gst),
                        category, notes, check.safe_name if check else None, stored_name,
                        check.size if check else None, check.mime_type if check else None,
                    ),
                )
                receipt_id = int(cur.lastrowid)
                self.activity.log("Uploaded", "receipt", receipt_id, f"{vendor} - ₹{total:,.2f}", conn=conn)
        except Exception:
            if stored_name:  # don't leave orphan files behind
                (self.upload_dir / stored_name).unlink(missing_ok=True)
            raise
        logger.info("Receipt %s saved (file=%s)", receipt_id, bool(stored_name))
        return self.get(receipt_id)

    # ----------------------------------------------------------------- read --
    def get(self, receipt_id: int) -> Receipt:
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM receipts WHERE id = ? AND business_id = ?", (int(receipt_id), self.business_id)
            ).fetchone()
        if row is None:
            raise NotFoundError(f"Receipt #{receipt_id} not found.")
        return _row_to_receipt(row)

    def search(
        self,
        text: str | None = None,
        categories: list[str] | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        min_amount: object | None = None,
        max_amount: object | None = None,
    ) -> list[Receipt]:
        """Filter receipts. All filters are optional and combined with AND."""
        sql = "SELECT * FROM receipts WHERE business_id = ?"
        params: list = [self.business_id]
        if text and text.strip():
            like = f"%{text.strip().lower()}%"
            sql += " AND (LOWER(vendor_name) LIKE ? OR LOWER(COALESCE(notes,'')) LIKE ? OR LOWER(category) LIKE ?)"
            params += [like, like, like]
        if categories:
            sql += f" AND category IN ({','.join('?' * len(categories))})"
            params += list(categories)
        if start_date and end_date and start_date > end_date:
            raise ValidationError("Start date must be on or before end date.")
        if start_date:
            sql += " AND receipt_date >= ?"
            params.append(parse_date(start_date).isoformat())
        if end_date:
            sql += " AND receipt_date <= ?"
            params.append(parse_date(end_date).isoformat())
        if min_amount not in (None, ""):
            sql += " AND amount_paise >= ?"
            params.append(to_paise(parse_amount(min_amount, "Minimum amount")))
        if max_amount not in (None, ""):
            sql += " AND amount_paise <= ?"
            params.append(to_paise(parse_amount(max_amount, "Maximum amount")))
        sql += " ORDER BY receipt_date DESC, id DESC"
        with self.db.connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [_row_to_receipt(r) for r in rows]

    def file_path(self, receipt: Receipt) -> Path | None:
        if not receipt.stored_filename:
            return None
        path = (self.upload_dir / receipt.stored_filename).resolve()
        if self.upload_dir.resolve() not in path.parents or not path.exists():
            return None
        return path

    def read_file(self, receipt: Receipt) -> bytes | None:
        path = self.file_path(receipt)
        return path.read_bytes() if path else None

    # --------------------------------------------------------------- delete --
    def delete(self, receipt_id: int) -> None:
        receipt = self.get(receipt_id)
        with self.db.connect() as conn:
            conn.execute("DELETE FROM receipts WHERE id = ? AND business_id = ?", (int(receipt_id), self.business_id))
            self.activity.log("Deleted", "receipt", int(receipt_id), receipt.vendor_name, conn=conn)
        path = self.file_path(receipt)
        if path:
            try:
                path.unlink()
            except OSError:
                logger.warning("Could not delete receipt file for #%s", receipt_id)

    # ------------------------------------------------------------ analytics --
    @staticmethod
    def to_dataframe(receipts: list[Receipt]) -> pd.DataFrame:
        columns = ["ID", "Date", "Vendor", "Category", "Amount", "GST", "Attachment", "Notes"]
        if not receipts:
            return pd.DataFrame(columns=columns)
        return pd.DataFrame(
            [
                {
                    "ID": r.id,
                    "Date": pd.Timestamp(r.receipt_date),
                    "Vendor": r.vendor_name,
                    "Category": r.category,
                    "Amount": float(r.amount),
                    "GST": float(r.gst_amount),
                    "Attachment": r.original_filename or "-",
                    "Notes": r.notes or "",
                }
                for r in receipts
            ],
            columns=columns,
        )

    def totals(self) -> dict[str, Decimal | int]:
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS n, COALESCE(SUM(amount_paise),0) AS amt, COALESCE(SUM(gst_paise),0) AS gst "
                "FROM receipts WHERE business_id = ?",
                (self.business_id,),
            ).fetchone()
        return {"count": int(row["n"]), "amount": from_paise(row["amt"]), "gst": from_paise(row["gst"])}

    def category_summary(self) -> pd.DataFrame:
        df = self.to_dataframe(self.search())
        if df.empty:
            return pd.DataFrame(columns=["Category", "Amount", "Count"])
        return (
            df.groupby("Category", as_index=False)
            .agg(Amount=("Amount", "sum"), Count=("ID", "count"))
            .sort_values("Amount", ascending=False, ignore_index=True)
        )

    def monthly_summary(self, months: int = 6, today: date | None = None) -> pd.DataFrame:
        """Expense totals for the last ``months`` calendar months (zero-filled)."""
        today = today or date.today()
        period_end = pd.Period(today, freq="M")
        index = pd.period_range(end=period_end, periods=months, freq="M")
        df = self.to_dataframe(self.search())
        if df.empty:
            totals = pd.Series(0.0, index=index)
        else:
            totals = df.groupby(df["Date"].dt.to_period("M"))["Amount"].sum().reindex(index, fill_value=0.0)
        return pd.DataFrame({"Month": [p.strftime("%b %Y") for p in index], "Amount": totals.values.astype(float)})
