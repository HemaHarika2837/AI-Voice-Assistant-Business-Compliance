"""Rate-Change Checker: which GST rate applies when dates straddle 22 Sep 2025."""

from __future__ import annotations

from datetime import date

import streamlit as st

from compliance_assistant.exceptions import ValidationError
from compliance_assistant.services.gst_calculator import calculate_gst, format_inr
from compliance_assistant.services.rate_history import COVERAGE_START, SOURCE, load_rates, time_of_supply
from compliance_assistant.ui.components import metric_card, page_header

page_header(
    "Rate-Change Checker",
    "GST rates changed on 22 Sep 2025. Enter your three dates to see whether the old or the new rate applies.",
    eyebrow="GST Tools",
)

records = [r for r in load_rates() if r.status == "changed" and not r.value_dependent]


def pct(rate) -> str:
    return "Nil" if rate == 0 else f"{rate.normalize():f}%"


with st.container(border=True):
    chosen = st.selectbox(
        f"Goods ({len(records)} items from the official list, type to search)", range(len(records)), key="rc_item",
        format_func=lambda i: f"{records[i].short_name} · HSN {records[i].hsn}",
        index=next(i for i, r in enumerate(records) if "shampoo" in r.description),
    )
    record = records[chosen]
    c1, c2, c3, c4 = st.columns(4)
    limits = {"min_value": COVERAGE_START, "format": "DD/MM/YYYY"}
    supply = c1.date_input("Goods supplied on", date(2025, 9, 18), key="rc_supply", **limits)
    invoice = c2.date_input("Invoice issued on", date(2025, 9, 25), key="rc_invoice", **limits)
    payment = c3.date_input("Payment received on", date(2025, 9, 30), key="rc_payment", **limits)
    amount = c4.number_input("Taxable value (₹)", min_value=1.0, value=10000.0, step=500.0, key="rc_amount")

if not (supply and invoice and payment):
    st.info("Enter all three dates.")
    st.stop()
result = time_of_supply(supply, invoice, payment)
rate, other = ((record.new_rate, record.old_rate) if result.uses_new_rate else (record.old_rate, record.new_rate))
try:
    tax, wrong = calculate_gst(amount, rate).total_gst, calculate_gst(amount, other).total_gst
except ValidationError as exc:
    st.error(str(exc))
    st.stop()

st.write("")
m = st.columns(4)
with m[0]:
    metric_card("Applicable rate", pct(rate), "new rate" if result.uses_new_rate else "old rate", accent=True)
with m[1]:
    metric_card("Time of supply", f"{result.date:%d %b %Y}", "decides the rate")
with m[2]:
    metric_card("GST payable", f"₹{format_inr(tax)}", f"on ₹{format_inr(amount)}")
with m[3]:
    metric_card("Error if wrong rate used", f"₹{format_inr(abs(tax - wrong))}", f"{pct(other)} instead of {pct(rate)}")

st.write("")
st.markdown(f"**Rule used:** CGST Act, Section {result.clause}" if result.clause[0].isdigit()
            else f"**Rule used:** {result.clause}")
if result.needs_review:
    st.warning("Here the payment date decides the result. For goods, Notification 66/2017 bases the time of supply on the "
               "invoice, so have a CA confirm this case.", icon="⚠️")
st.caption(f"Source: {SOURCE}. Later notifications are not included. Guidance only, not tax advice.")
