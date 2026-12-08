"""Deterministic GST arithmetic.

Financial calculations are *never* delegated to the language model. This module
uses ``Decimal`` with half-up rounding to 2 places.

Rules implemented
-----------------
* Intra-state supply (same state): tax is split equally into CGST + SGST/UTGST.
* Inter-state supply (different states / imports / SEZ): full rate as IGST.
* Exclusive pricing: GST is added on top of the entered amount.
* Inclusive pricing: the entered amount already contains GST, so the taxable
  value is back-calculated as ``amount * 100 / (100 + rate)``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from typing import Iterable

from ..validators import parse_amount, parse_rate, round_money

ZERO = Decimal("0.00")

# Common rate presets. Since 22 Sep 2025 most items use 5% or 18% (40% for
# specified luxury/sin goods); 12% and 28% remain for legacy/transitional use.
RATE_PRESETS: tuple[Decimal, ...] = tuple(
    Decimal(r) for r in ("0", "0.25", "3", "5", "12", "18", "28", "40")
)


class TransactionType(str, Enum):
    INTRA_STATE = "intra_state"
    INTER_STATE = "inter_state"

    @property
    def label(self) -> str:
        return "Intra-state (CGST + SGST)" if self is TransactionType.INTRA_STATE else "Inter-state (IGST)"


class PriceMode(str, Enum):
    EXCLUSIVE = "exclusive"
    INCLUSIVE = "inclusive"

    @property
    def label(self) -> str:
        return "GST exclusive (add GST)" if self is PriceMode.EXCLUSIVE else "GST inclusive (extract GST)"


@dataclass(frozen=True)
class GSTBreakdown:
    taxable_value: Decimal
    gst_rate: Decimal
    transaction_type: TransactionType
    price_mode: PriceMode
    cgst: Decimal
    sgst: Decimal
    igst: Decimal
    total_gst: Decimal
    invoice_total: Decimal

    @property
    def cgst_rate(self) -> Decimal:
        return self.gst_rate / 2 if self.transaction_type is TransactionType.INTRA_STATE else ZERO

    @property
    def igst_rate(self) -> Decimal:
        return self.gst_rate if self.transaction_type is TransactionType.INTER_STATE else ZERO

    def as_dict(self) -> dict[str, str]:
        return {
            "Taxable value": f"{self.taxable_value:.2f}",
            "GST rate (%)": f"{self.gst_rate.normalize():f}",
            "CGST": f"{self.cgst:.2f}",
            "SGST/UTGST": f"{self.sgst:.2f}",
            "IGST": f"{self.igst:.2f}",
            "Total GST": f"{self.total_gst:.2f}",
            "Invoice total": f"{self.invoice_total:.2f}",
        }

    def summary(self) -> str:
        """Human-readable explanation used by the chat assistant."""
        lines = [
            f"**{self.transaction_type.label}, {self.price_mode.label} @ {self.gst_rate.normalize():f}%**",
            "",
            f"- Taxable value: ₹{format_inr(self.taxable_value)}",
        ]
        if self.transaction_type is TransactionType.INTRA_STATE:
            half = f"{self.cgst_rate.normalize():f}"
            lines += [
                f"- CGST @ {half}%: ₹{format_inr(self.cgst)}",
                f"- SGST/UTGST @ {half}%: ₹{format_inr(self.sgst)}",
            ]
        else:
            lines.append(f"- IGST @ {self.gst_rate.normalize():f}%: ₹{format_inr(self.igst)}")
        lines += [
            f"- **Total GST: ₹{format_inr(self.total_gst)}**",
            f"- **Invoice total: ₹{format_inr(self.invoice_total)}**",
        ]
        return "\n".join(lines)


def _coerce_enum(value, enum_cls):
    return value if isinstance(value, enum_cls) else enum_cls(value)


def calculate_gst(
    amount: object,
    rate: object,
    transaction_type: TransactionType | str = TransactionType.INTRA_STATE,
    price_mode: PriceMode | str = PriceMode.EXCLUSIVE,
) -> GSTBreakdown:
    """Calculate a full GST breakdown for one amount."""
    value = parse_amount(amount, "Amount")
    gst_rate = parse_rate(rate)
    txn = _coerce_enum(transaction_type, TransactionType)
    mode = _coerce_enum(price_mode, PriceMode)

    if mode is PriceMode.INCLUSIVE:
        invoice_total = round_money(value)
        taxable = round_money(value * 100 / (100 + gst_rate))
        total_gst = invoice_total - taxable
        if txn is TransactionType.INTRA_STATE:
            cgst = round_money(total_gst / 2)
            sgst = total_gst - cgst  # keeps CGST + SGST == total exactly
            igst = ZERO
        else:
            cgst = sgst = ZERO
            igst = total_gst
    else:
        taxable = round_money(value)
        if txn is TransactionType.INTRA_STATE:
            cgst = sgst = round_money(taxable * gst_rate / 200)
            igst = ZERO
        else:
            cgst = sgst = ZERO
            igst = round_money(taxable * gst_rate / 100)
        total_gst = cgst + sgst + igst
        invoice_total = taxable + total_gst

    return GSTBreakdown(
        taxable_value=taxable,
        gst_rate=gst_rate,
        transaction_type=txn,
        price_mode=mode,
        cgst=cgst,
        sgst=sgst,
        igst=igst,
        total_gst=total_gst,
        invoice_total=invoice_total,
    )


@dataclass(frozen=True)
class InvoiceTotals:
    lines: list[GSTBreakdown]
    taxable_value: Decimal
    cgst: Decimal
    sgst: Decimal
    igst: Decimal
    total_gst: Decimal
    invoice_total: Decimal


def calculate_invoice(
    items: Iterable[tuple[object, object]],
    transaction_type: TransactionType | str = TransactionType.INTRA_STATE,
    price_mode: PriceMode | str = PriceMode.EXCLUSIVE,
) -> InvoiceTotals:
    """Line-wise GST for a multi-item invoice; each item is ``(amount, rate)``."""
    lines = [calculate_gst(a, r, transaction_type, price_mode) for a, r in items]

    def total(attr: str) -> Decimal:
        return sum((getattr(line, attr) for line in lines), ZERO)

    return InvoiceTotals(
        lines=lines,
        taxable_value=total("taxable_value"),
        cgst=total("cgst"),
        sgst=total("sgst"),
        igst=total("igst"),
        total_gst=total("total_gst"),
        invoice_total=total("invoice_total"),
    )


def format_inr(value: Decimal | float | int) -> str:
    """Format a number using the Indian digit grouping (12,34,567.89)."""
    amount = round_money(Decimal(str(value)))
    sign = "-" if amount < 0 else ""
    integer, _, fraction = f"{abs(amount):.2f}".partition(".")
    if len(integer) > 3:
        head, tail = integer[:-3], integer[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        integer = ",".join(groups + [tail])
    return f"{sign}{integer}.{fraction}"


# --------------------------------------------------------------------------- #
# Natural-language calculation requests ("calculate 18% GST on 25,000")
# --------------------------------------------------------------------------- #
_RATE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:%|percent|per\s*cent)", re.IGNORECASE)
_AMOUNT_RE = re.compile(
    r"(?:₹|rs\.?|inr)?\s*(\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?)\s*(lakhs?|lacs?|crores?|cr|k|thousand)?",
    re.IGNORECASE,
)
_MULTIPLIERS = {
    "k": 1_000, "thousand": 1_000, "lakh": 100_000, "lakhs": 100_000, "lac": 100_000,
    "lacs": 100_000, "crore": 10_000_000, "crores": 10_000_000, "cr": 10_000_000,
}
_CALC_TRIGGERS = re.compile(
    r"\b(calculate|calc|compute|how much|what is|what's|find|work out|gst on|tax on|total)\b",
    re.IGNORECASE,
)
_INCLUSIVE_RE = re.compile(
    r"\b(inclusive|including gst|incl\.?|includes gst|gst included|extract|reverse calculat\w*)\b"
)


@dataclass(frozen=True)
class CalculationRequest:
    amount: Decimal
    rate: Decimal
    transaction_type: TransactionType
    price_mode: PriceMode


def parse_calculation_request(text: str) -> CalculationRequest | None:
    """Detect a GST arithmetic question and extract its parameters.

    Returns ``None`` when the text is not clearly a calculation (so the
    question is answered by the knowledge base / AI instead).
    """
    if not text or "gst" not in text.lower() and "igst" not in text.lower():
        return None
    rate_match = _RATE_RE.search(text)
    if not rate_match or not _CALC_TRIGGERS.search(text):
        return None

    amount: Decimal | None = None
    for match in _AMOUNT_RE.finditer(text):
        # skip the number that is the rate itself
        if match.start(1) == rate_match.start(1):
            continue
        number = Decimal(match.group(1).replace(",", ""))
        unit = (match.group(2) or "").lower()
        amount = number * _MULTIPLIERS.get(unit, 1)
        break
    if amount is None or amount <= 0:
        return None

    try:
        rate = parse_rate(rate_match.group(1))
    except ValueError:
        return None

    lowered = text.lower()
    inter = any(k in lowered for k in ("igst", "inter-state", "interstate", "inter state", "another state", "different state", "outside the state"))
    inclusive = bool(_INCLUSIVE_RE.search(lowered))
    return CalculationRequest(
        amount=amount,
        rate=rate,
        transaction_type=TransactionType.INTER_STATE if inter else TransactionType.INTRA_STATE,
        price_mode=PriceMode.INCLUSIVE if inclusive else PriceMode.EXCLUSIVE,
    )
