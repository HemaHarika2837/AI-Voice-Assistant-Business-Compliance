"""Receipt management: validated upload, search/filter, preview, insights."""

from __future__ import annotations

from datetime import date

import plotly.graph_objects as go
import streamlit as st

from compliance_assistant.exceptions import ComplianceAppError
from compliance_assistant.services.gst_calculator import format_inr
from compliance_assistant.services.receipt_service import RECEIPT_CATEGORIES
from compliance_assistant.ui.components import metric_card, page_header
from compliance_assistant.ui.context import flash, get_container
from compliance_assistant.ui.theme import PRIMARY, plotly_layout

c = get_container()
max_mb = c.settings.max_upload_mb

page_header(
    "Receipts",
    "Upload and organise expense receipts for bookkeeping and Input Tax Credit records.",
    eyebrow="Records",
)

totals = c.receipts.totals()
m = st.columns(3)
with m[0]:
    metric_card("Receipts stored", str(totals["count"]), "PDF, PNG or JPG", "🧾", accent=True)
with m[1]:
    metric_card("Total expenses", f"₹{format_inr(totals['amount'])}", "sum of receipt totals", "💳")
with m[2]:
    metric_card("GST on purchases", f"₹{format_inr(totals['gst'])}", "potential ITC - verify eligibility", "📥")
st.write("")

list_tab, upload_tab, insight_tab = st.tabs(["All receipts", "⬆️ Upload receipt", "Insights"])

# ------------------------------------------------------------- upload ---
with upload_tab:
    with st.form("upload_receipt", clear_on_submit=True):
        uploaded = st.file_uploader(
            f"Receipt file (PDF, PNG, JPG · max {max_mb} MB)", type=["pdf", "png", "jpg", "jpeg"],
            help="Optional - you can also record a receipt without attaching a file.",
        )
        c1, c2 = st.columns(2)
        vendor = c1.text_input("Vendor name *", max_chars=120, placeholder="e.g. Sharma Stationers")
        when = c2.date_input("Receipt date *", date.today(), max_value=date.today())
        c3, c4, c5 = st.columns(3)
        amount = c3.number_input("Total amount (₹) *", min_value=0.0, step=100.0, format="%.2f")
        gst = c4.number_input("GST included (₹)", min_value=0.0, step=10.0, format="%.2f",
                              help="GST shown on the receipt, if any.")
        category = c5.selectbox("Category *", RECEIPT_CATEGORIES)
        notes = st.text_area("Notes", max_chars=500, placeholder="Invoice number, purpose, etc.")
        if st.form_submit_button("Save receipt", type="primary"):
            try:
                saved = c.receipts.add(
                    vendor_name=vendor, receipt_date=when, amount=amount, gst_amount=gst, category=category,
                    notes=notes, file_name=uploaded.name if uploaded else None,
                    file_bytes=uploaded.getvalue() if uploaded else None,
                )
            except ComplianceAppError as exc:
                st.error(str(exc))
            else:
                flash(f"Receipt from {saved.vendor_name} saved")
                st.rerun()

# --------------------------------------------------------------- list ---
with list_tab:
    f1, f2, f3 = st.columns([2, 2, 2])
    text = f1.text_input("Search", placeholder="Vendor, notes or category", key="rc_search")
    cats = f2.multiselect("Category", RECEIPT_CATEGORIES, key="rc_cats")
    period = f3.date_input("Date range", value=(), key="rc_dates", help="Pick a start and end date")
    start = end = None
    if isinstance(period, (list, tuple)) and len(period) == 2:
        start, end = period
    try:
        receipts = c.receipts.search(text=text, categories=cats, start_date=start, end_date=end)
    except ComplianceAppError as exc:
        st.error(str(exc))
        receipts = []

    df = c.receipts.to_dataframe(receipts)
    st.caption(f"{len(receipts)} receipt(s) · ₹{format_inr(df['Amount'].sum() if not df.empty else 0)} total")
    if df.empty:
        st.info("No receipts found. Upload one from the **Upload receipt** tab.")
    else:
        st.dataframe(
            df, hide_index=True, width="stretch",
            column_config={
                "ID": st.column_config.NumberColumn(width="small"),
                "Date": st.column_config.DateColumn(format="DD MMM YYYY"),
                "Amount": st.column_config.NumberColumn("Amount (₹)", format="%.2f"),
                "GST": st.column_config.NumberColumn("GST (₹)", format="%.2f"),
            },
        )
        st.download_button("Export filtered receipts (CSV)", df.to_csv(index=False).encode("utf-8"),
                           file_name="receipts.csv", mime="text/csv")

        st.markdown("**Receipt details**")
        options = {r.id: r for r in receipts}
        chosen_id = st.selectbox(
            "Select a receipt", list(options),
            format_func=lambda i: f"#{i} · {options[i].vendor_name} · ₹{format_inr(options[i].amount)} · {options[i].receipt_date:%d %b %Y}",
        )
        r = options[chosen_id]
        with st.container(border=True):
            left, right = st.columns([2, 3])
            with left:
                st.markdown(f"**{r.vendor_name}**")
                st.markdown(
                    f"Date: {r.receipt_date:%d %b %Y}  \nCategory: {r.category}  \n"
                    f"Amount: ₹{format_inr(r.amount)}  \nGST: ₹{format_inr(r.gst_amount)}"
                )
                if r.notes:
                    st.caption(r.notes)
                data = c.receipts.read_file(r)
                if data:
                    st.download_button("Download file", data, file_name=r.original_filename or "receipt",
                                       mime=r.mime_type, icon=":material/download:")
                confirm = st.checkbox("Confirm delete", key=f"rc_confirm_{r.id}")
                if st.button("Delete receipt", icon=":material/delete:", disabled=not confirm, key=f"rc_del_{r.id}"):
                    c.receipts.delete(r.id)
                    flash("Receipt deleted")
                    st.rerun()
            with right:
                if data and r.is_image:
                    st.image(data, caption=r.original_filename, width="stretch")
                elif data:
                    st.info(f"📄 {r.original_filename} ({(r.file_size or 0) / 1024:.0f} KB) - PDF preview available via download.")
                else:
                    st.caption("No file attached to this receipt.")

# ----------------------------------------------------------- insights ---
with insight_tab:
    by_cat = c.receipts.category_summary()
    if by_cat.empty:
        st.info("Insights appear once you have saved receipts.")
    else:
        left, right = st.columns(2)
        with left:
            with st.container(border=True):
                st.markdown("**Spend by category**")
                top = by_cat.iloc[::-1]
                fig = go.Figure(go.Bar(
                    x=top["Amount"], y=top["Category"], orientation="h", marker=dict(color=PRIMARY, cornerradius=4),
                    customdata=top["Count"], hovertemplate="<b>%{y}</b><br>₹%{x:,.2f} · %{customdata} receipt(s)<extra></extra>",
                ))
                fig.update_layout(**plotly_layout(height=max(240, 42 * len(top)),
                                                  xaxis=dict(gridcolor="#EEF2F6", tickprefix="₹", zeroline=False),
                                                  yaxis=dict(showgrid=False)))
                st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        with right:
            with st.container(border=True):
                st.markdown("**Monthly trend** · last 12 months")
                monthly = c.receipts.monthly_summary(12)
                fig = go.Figure(go.Bar(
                    x=monthly["Month"], y=monthly["Amount"], marker=dict(color=PRIMARY, cornerradius=4),
                    hovertemplate="<b>%{x}</b><br>₹%{y:,.2f}<extra></extra>",
                ))
                fig.update_layout(**plotly_layout(yaxis=dict(gridcolor="#EEF2F6", tickprefix="₹", zeroline=False)))
                st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        st.dataframe(by_cat, hide_index=True, width="stretch",
                     column_config={"Amount": st.column_config.NumberColumn("Amount (₹)", format="%.2f")})
