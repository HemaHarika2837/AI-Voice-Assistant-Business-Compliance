"""GST calculator: single amount and multi-line invoice, computed with Decimal."""

from __future__ import annotations

from decimal import Decimal

import pandas as pd
import streamlit as st

from compliance_assistant.exceptions import ValidationError
from compliance_assistant.services.gst_calculator import (
    RATE_PRESETS,
    PriceMode,
    TransactionType,
    calculate_gst,
    calculate_invoice,
    format_inr,
)
from compliance_assistant.ui.components import metric_card, page_header

page_header(
    "GST Calculator",
    "Exact CGST, SGST and IGST calculations. Done in Python with decimal arithmetic - never by the AI.",
    eyebrow="GST Tools",
)

single_tab, invoice_tab, how_tab = st.tabs(["Single amount", "Multi-item invoice", "How it's calculated"])

with single_tab:
    with st.container(border=True):
        c1, c2 = st.columns(2)
        amount = c1.number_input("Amount (₹)", min_value=0.0, max_value=1e11, value=10000.0, step=100.0, format="%.2f")
        rate_options = [f"{r.normalize():f}%" for r in RATE_PRESETS] + ["Custom"]
        choice = c2.selectbox("GST rate", rate_options, index=rate_options.index("18%"),
                              help="Since 22 Sep 2025 most items are 5% or 18% (40% for specified goods). Check your HSN/SAC rate.")
        if choice == "Custom":
            rate = c2.number_input("Custom rate (%)", min_value=0.0, max_value=100.0, value=18.0, step=0.25)
        else:
            rate = Decimal(choice.rstrip("%"))
        c3, c4 = st.columns(2)
        txn = c3.radio(
            "Transaction type", list(TransactionType), format_func=lambda x: x.label, horizontal=True,
            help="Same state → CGST + SGST. Different state, import or SEZ → IGST.",
        )
        mode = c4.radio("Price entered is", list(PriceMode), format_func=lambda x: x.label, horizontal=True)

    try:
        result = calculate_gst(amount, rate, txn, mode)
    except ValidationError as exc:
        st.error(str(exc))
        st.stop()

    st.write("")
    m = st.columns(4)
    with m[0]:
        metric_card("Taxable value", f"₹{format_inr(result.taxable_value)}", "before GST", accent=True)
    if txn is TransactionType.INTRA_STATE:
        with m[1]:
            metric_card(f"CGST @ {result.cgst_rate.normalize():f}%", f"₹{format_inr(result.cgst)}", "Central GST")
        with m[2]:
            metric_card(f"SGST @ {result.cgst_rate.normalize():f}%", f"₹{format_inr(result.sgst)}", "State GST / UTGST")
    else:
        with m[1]:
            metric_card(f"IGST @ {result.igst_rate.normalize():f}%", f"₹{format_inr(result.igst)}", "Integrated GST")
        with m[2]:
            metric_card("CGST + SGST", "₹0.00", "not applicable inter-state")
    with m[3]:
        metric_card("Invoice total", f"₹{format_inr(result.invoice_total)}", f"Total GST ₹{format_inr(result.total_gst)}")

    st.write("")
    breakdown = pd.DataFrame([result.as_dict()]).T.reset_index()
    breakdown.columns = ["Component", "Value"]
    with st.expander("Breakdown table & export"):
        st.dataframe(breakdown, hide_index=True, width="stretch")
        st.download_button(
            "Download breakdown (CSV)", breakdown.to_csv(index=False).encode("utf-8"),
            file_name="gst_breakdown.csv", mime="text/csv",
        )

with invoice_tab:
    st.caption("Add one row per line item. GST is calculated per line and summed (standard invoice practice).")
    itxn = st.radio("Transaction type", list(TransactionType), format_func=lambda x: x.label,
                    horizontal=True, key="inv_txn")
    default_items = pd.DataFrame(
        {"Item": ["Consulting service", "Laptop stand", "Printer paper"],
         "Quantity": [1, 2, 5], "Unit price (₹)": [25000.0, 1499.0, 320.0], "GST rate (%)": [18.0, 18.0, 5.0]}
    )
    items = st.data_editor(
        default_items, num_rows="dynamic", width="stretch", key="invoice_items",
        column_config={
            "Quantity": st.column_config.NumberColumn(min_value=0, step=1),
            "Unit price (₹)": st.column_config.NumberColumn(min_value=0.0, format="%.2f"),
            "GST rate (%)": st.column_config.NumberColumn(min_value=0.0, max_value=100.0, step=0.25),
        },
    )
    clean = items.dropna(subset=["Quantity", "Unit price (₹)", "GST rate (%)"])
    if clean.empty:
        st.info("Add at least one complete line item.")
    else:
        try:
            line_values = [
                (Decimal(str(q)) * Decimal(str(p)), r)
                for q, p, r in zip(clean["Quantity"], clean["Unit price (₹)"], clean["GST rate (%)"])
            ]
            invoice = calculate_invoice(line_values, itxn, PriceMode.EXCLUSIVE)
        except (ValidationError, ArithmeticError) as exc:
            st.error(f"Check your line items: {exc}")
        else:
            out = clean.copy()
            out["Taxable (₹)"] = [float(l.taxable_value) for l in invoice.lines]
            if itxn is TransactionType.INTRA_STATE:
                out["CGST (₹)"] = [float(l.cgst) for l in invoice.lines]
                out["SGST (₹)"] = [float(l.sgst) for l in invoice.lines]
            else:
                out["IGST (₹)"] = [float(l.igst) for l in invoice.lines]
            out["Line total (₹)"] = [float(l.invoice_total) for l in invoice.lines]
            st.dataframe(out, hide_index=True, width="stretch",
                         column_config={c: st.column_config.NumberColumn(format="%.2f") for c in out.columns if "₹" in c})
            t = st.columns(4)
            with t[0]:
                metric_card("Taxable value", f"₹{format_inr(invoice.taxable_value)}", f"{len(invoice.lines)} line(s)", accent=True)
            with t[1]:
                metric_card("CGST + SGST", f"₹{format_inr(invoice.cgst + invoice.sgst)}", "intra-state")
            with t[2]:
                metric_card("IGST", f"₹{format_inr(invoice.igst)}", "inter-state")
            with t[3]:
                metric_card("Invoice total", f"₹{format_inr(invoice.invoice_total)}", f"GST ₹{format_inr(invoice.total_gst)}")
            st.download_button("Download invoice calculation (CSV)", out.to_csv(index=False).encode("utf-8"),
                               file_name="invoice_gst.csv", mime="text/csv")

with how_tab:
    st.markdown(
        r"""
**GST exclusive** (price before tax)
- Taxable value = amount
- Intra-state: CGST = SGST = taxable × (rate ÷ 2) ÷ 100
- Inter-state: IGST = taxable × rate ÷ 100
- Invoice total = taxable + total GST

**GST inclusive** (price already includes tax)
- Taxable value = amount × 100 ÷ (100 + rate)
- Total GST = amount − taxable value, split equally into CGST/SGST for intra-state

**Rounding:** each component is rounded half-up to 2 decimals using Python's `Decimal`,
which avoids floating-point errors such as `0.1 + 0.2 = 0.30000000000000004`.

**Example:** ₹10,000 @ 18% intra-state → CGST ₹900 + SGST ₹900 = ₹1,800 GST → invoice ₹11,800.
"""
    )
