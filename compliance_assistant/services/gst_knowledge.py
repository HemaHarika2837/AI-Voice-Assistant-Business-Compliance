"""Curated GST reference content.

This is the *non-AI* knowledge layer. Every entry is hand-written, cites the
official source to confirm against, and is shown in the UI with a
"Curated reference" badge so users can tell it apart from AI-generated text.

Deliberately general: rates, thresholds and due dates are notified by
CBIC/GST Council and can be changed or extended at any time, so entries say
"typically" and point to the official portals rather than stating a specific
current deadline. The assistant never files returns.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

CONTENT_REVIEWED_ON = "2026-12-08"
OFFICIAL_SOURCES = {
    "GST Portal (GSTN)": "https://www.gst.gov.in",
    "CBIC GST": "https://cbic-gst.gov.in",
    "GST Council": "https://gstcouncil.gov.in",
}
DISCLAIMER = (
    "General information for awareness only - not legal or tax advice. GST rates, "
    "thresholds and due dates are notified by the Government and may change or be "
    "extended. Always confirm on gst.gov.in / cbic-gst.gov.in or with a Chartered Accountant."
)


@dataclass(frozen=True)
class KnowledgeEntry:
    id: str
    title: str
    category: str
    keywords: tuple[str, ...]
    content: str
    source: str = "https://cbic-gst.gov.in"
    related: tuple[str, ...] = field(default_factory=tuple)


KNOWLEDGE_BASE: tuple[KnowledgeEntry, ...] = (
    KnowledgeEntry(
        id="what_is_gst",
        title="What is GST?",
        category="Basics",
        keywords=("what is gst", "goods and services tax", "gst meaning", "gst basics", "explain gst", "introduction", "define gst"),
        content=(
            "**Goods and Services Tax (GST)** is India's destination-based indirect tax on the "
            "supply of goods and services, introduced on **1 July 2017**. It replaced many "
            "earlier taxes (VAT, service tax, central excise and others).\n\n"
            "- Levied at every stage of supply, but businesses claim **Input Tax Credit (ITC)** "
            "for GST paid on purchases, so tax is effectively paid only on value addition.\n"
            "- It is a **dual GST**: the Centre and States tax the same transaction together "
            "(CGST + SGST/UTGST within a state, IGST between states).\n"
            "- Administered through the GST Network portal (gst.gov.in)."
        ),
        related=("cgst_sgst_igst", "input_tax_credit"),
    ),
    KnowledgeEntry(
        id="cgst_sgst_igst",
        title="CGST vs SGST vs IGST",
        category="Basics",
        keywords=("cgst", "sgst", "igst", "utgst", "difference", "intra state", "inter state", "intrastate", "interstate", "central gst", "state gst", "integrated gst"),
        content=(
            "| Component | Applies to | Collected by |\n"
            "|---|---|---|\n"
            "| **CGST** (Central GST) | Supply *within* the same state | Central Government |\n"
            "| **SGST / UTGST** | Supply *within* the same state / union territory | State / UT Government |\n"
            "| **IGST** (Integrated GST) | Supply *between* states, imports, supplies to SEZ | Central Government (then shared with the destination state) |\n\n"
            "**Example:** an 18% item sold within Maharashtra = 9% CGST + 9% SGST. "
            "The same item sold from Maharashtra to Karnataka = 18% IGST.\n\n"
            "Which applies depends on the **place of supply** compared with the supplier's location. "
            "Use the GST Calculator page for exact figures."
        ),
        related=("place_of_supply", "gst_rates"),
    ),
    KnowledgeEntry(
        id="registration_threshold",
        title="Who must register for GST?",
        category="Registration",
        keywords=("registration", "register", "threshold", "turnover limit", "20 lakh", "40 lakh", "mandatory registration", "need gst number", "gstin required", "who needs"),
        content=(
            "Registration is required when **aggregate annual turnover** exceeds the threshold:\n\n"
            "- **Supply of goods:** ₹40 lakh in most states (₹20 lakh in some states; ₹10 lakh in certain special-category states).\n"
            "- **Supply of services:** ₹20 lakh (₹10 lakh in special-category states).\n\n"
            "Some businesses must register **regardless of turnover**, for example: inter-state "
            "suppliers of goods, casual and non-resident taxable persons, persons liable under "
            "reverse charge, e-commerce operators and certain sellers through e-commerce, and "
            "input service distributors.\n\n"
            "Thresholds and state options are notified - confirm the current limit for your "
            "state on gst.gov.in."
        ),
        source="https://www.gst.gov.in",
        related=("registration_process", "gstin_format"),
    ),
    KnowledgeEntry(
        id="registration_process",
        title="How GST registration works",
        category="Registration",
        keywords=("how to register", "registration process", "apply gst", "gst reg-01", "reg-01", "documents for registration", "new registration", "steps to register"),
        content=(
            "Registration is done online on **gst.gov.in → Services → Registration → New Registration** (form **GST REG-01**).\n\n"
            "1. **Part A:** PAN, mobile number and email are verified by OTP; a Temporary Reference Number (TRN) is generated.\n"
            "2. **Part B:** business details, promoters/partners, principal place of business, bank account and HSN/SAC of main goods/services.\n"
            "3. Upload documents - typically PAN, proof of business address, photographs, constitution document and bank proof.\n"
            "4. Aadhaar authentication (or physical verification where opted out / required).\n"
            "5. After approval the **GSTIN** and registration certificate (**REG-06**) are issued.\n\n"
            "This assistant explains the process only; it cannot submit applications."
        ),
        source="https://www.gst.gov.in",
        related=("gstin_format",),
    ),
    KnowledgeEntry(
        id="gstin_format",
        title="Understanding the GSTIN format",
        category="Registration",
        keywords=("gstin", "gst number", "gstin format", "15 digit", "gst identification number", "validate gstin", "check digit"),
        content=(
            "A GSTIN is a **15-character** identifier:\n\n"
            "- Characters **1-2:** state code (e.g., 27 = Maharashtra, 29 = Karnataka, 07 = Delhi)\n"
            "- Characters **3-12:** the PAN of the business\n"
            "- Character **13:** entity number for the same PAN in that state (1-9, then A-Z)\n"
            "- Character **14:** 'Z' by default\n"
            "- Character **15:** checksum character\n\n"
            "This app validates format, state code and checksum when you save your business profile."
        ),
        source="https://www.gst.gov.in",
    ),
    KnowledgeEntry(
        id="returns_overview",
        title="Common GST returns",
        category="Filing",
        keywords=("return", "returns", "gstr", "gstr-1", "gstr1", "gstr-3b", "gstr3b", "gstr-9", "gstr9", "gstr-4", "cmp-08", "cmp08", "annual return", "which return", "filing"),
        content=(
            "| Return | Purpose | Who files |\n"
            "|---|---|---|\n"
            "| **GSTR-1** | Details of outward supplies (sales invoices) | Regular taxpayers - monthly, or quarterly under QRMP |\n"
            "| **GSTR-3B** | Summary return: tax liability, ITC claimed and tax payment | Regular taxpayers - monthly, or quarterly under QRMP |\n"
            "| **GSTR-2B** | Auto-drafted ITC statement (read-only, not filed) | Generated for recipients |\n"
            "| **GSTR-9** | Annual return | Regular taxpayers above the notified turnover limit |\n"
            "| **CMP-08** | Quarterly statement-cum-challan | Composition taxpayers |\n"
            "| **GSTR-4** | Annual return | Composition taxpayers |\n\n"
            "Returns are filed on gst.gov.in. This assistant can help you **track** them as reminders but does not file returns."
        ),
        source="https://www.gst.gov.in",
        related=("filing_due_dates", "qrmp_scheme", "composition_scheme"),
    ),
    KnowledgeEntry(
        id="filing_due_dates",
        title="General filing due-date pattern",
        category="Filing",
        keywords=("due date", "deadline", "deadlines", "last date", "when to file", "filing date", "due dates", "due",
                  "gstr-1 due", "gstr-3b due", "gstr-9 due", "cmp-08 due", "11th", "20th", "13th"),
        content=(
            "The **statutory pattern** has typically been (for the following month/quarter):\n\n"
            "- **GSTR-1 (monthly):** 11th of the next month\n"
            "- **GSTR-1 (QRMP, quarterly):** 13th of the month after the quarter\n"
            "- **GSTR-3B (monthly):** 20th of the next month\n"
            "- **GSTR-3B (QRMP):** 22nd or 24th of the month after the quarter, depending on the state\n"
            "- **CMP-08 (composition):** 18th of the month after the quarter\n"
            "- **GSTR-9 (annual):** 31 December after the end of the financial year\n\n"
            "⚠️ **These are general patterns, not a live calendar.** The Government frequently "
            "**extends** due dates by notification. Always check the current due date on "
            "gst.gov.in before filing, and add it as a reminder on the Reminders page."
        ),
        source="https://www.gst.gov.in",
        related=("late_fee_interest", "returns_overview"),
    ),
    KnowledgeEntry(
        id="qrmp_scheme",
        title="QRMP scheme (quarterly returns, monthly payment)",
        category="Filing",
        keywords=("qrmp", "quarterly return", "monthly payment", "pmt-06", "iff", "invoice furnishing facility", "quarterly filing", "small taxpayer"),
        content=(
            "The **Quarterly Return Monthly Payment (QRMP)** scheme is optional for taxpayers with "
            "aggregate turnover up to **₹5 crore**.\n\n"
            "- File **GSTR-1 and GSTR-3B quarterly** instead of monthly.\n"
            "- **Pay tax monthly** for the first two months of the quarter using challan **PMT-06** "
            "(fixed-sum method or self-assessment method).\n"
            "- The optional **Invoice Furnishing Facility (IFF)** lets you upload B2B invoices in "
            "the first two months so your customers can claim ITC sooner."
        ),
        source="https://www.gst.gov.in",
    ),
    KnowledgeEntry(
        id="composition_scheme",
        title="Composition scheme",
        category="Registration",
        keywords=("composition", "composition scheme", "cmp-02", "small business scheme", "flat rate", "composition dealer", "bill of supply"),
        content=(
            "The **composition scheme** is a simplified option for small taxpayers:\n\n"
            "- Turnover limit: generally **₹1.5 crore** (₹75 lakh in certain special-category states); "
            "**₹50 lakh** for eligible service providers.\n"
            "- Tax is paid at a low **flat rate on turnover** (commonly 1% for traders/manufacturers, "
            "5% for restaurants, 6% for eligible service providers - check current notifications).\n"
            "- Composition dealers **cannot collect GST** from customers, **cannot claim ITC**, "
            "issue a **bill of supply** instead of a tax invoice, and generally cannot make inter-state outward supplies.\n"
            "- Returns: **CMP-08** quarterly and **GSTR-4** annually."
        ),
        related=("returns_overview",),
    ),
    KnowledgeEntry(
        id="invoice_requirements",
        title="What must a GST tax invoice contain?",
        category="Invoicing",
        keywords=("invoice", "tax invoice", "invoice requirements", "invoice format", "bill", "rule 46", "mandatory fields", "invoice details", "what to include"),
        content=(
            "Under **Rule 46 of the CGST Rules**, a tax invoice should include:\n\n"
            "- Supplier's **name, address and GSTIN**\n"
            "- A **consecutive serial number** (max 16 characters, unique for the financial year)\n"
            "- **Date of issue**\n"
            "- Recipient's name, address and **GSTIN** (if registered)\n"
            "- **HSN code** (goods) or **SAC** (services)\n"
            "- Description, quantity and unit of goods/services\n"
            "- Total value and **taxable value** after discounts\n"
            "- **Rate and amount** of CGST, SGST/UTGST, IGST and cess as applicable\n"
            "- **Place of supply** with state name (for inter-state supplies)\n"
            "- Whether tax is payable on **reverse charge**\n"
            "- Signature or digital signature of the supplier\n\n"
            "Businesses above the notified turnover limit must also generate **e-invoices** (IRN) through the Invoice Registration Portal."
        ),
        related=("e_invoicing", "hsn_sac"),
    ),
    KnowledgeEntry(
        id="input_tax_credit",
        title="Input Tax Credit (ITC)",
        category="Basics",
        keywords=("itc", "input tax credit", "input credit", "claim credit", "set off", "gstr-2b", "credit on purchases", "blocked credit"),
        content=(
            "**ITC** lets you reduce your output GST by the GST you paid on business purchases.\n\n"
            "Key conditions (Section 16, CGST Act):\n"
            "- You hold a valid **tax invoice** or debit note.\n"
            "- You have **received** the goods or services.\n"
            "- The supplier has **reported the invoice** (it appears in your **GSTR-2B**) and paid the tax.\n"
            "- You have filed your own return.\n\n"
            "Some credits are **blocked** under Section 17(5) - e.g., most motor vehicles, food and "
            "beverages, personal consumption. Keep your purchase receipts organised (Receipts page) "
            "to support ITC claims."
        ),
        related=("record_keeping",),
    ),
    KnowledgeEntry(
        id="reverse_charge",
        title="Reverse Charge Mechanism (RCM)",
        category="Basics",
        keywords=("reverse charge", "rcm", "recipient pays", "gta", "legal services", "unregistered supplier"),
        content=(
            "Under **reverse charge**, the **recipient** (not the supplier) pays GST to the Government.\n\n"
            "Applies to notified goods/services - common examples include goods transport agency "
            "(GTA) services in certain cases, legal services from advocates, and sponsorship services - "
            "and to certain purchases from unregistered persons as notified.\n\n"
            "Tax paid under RCM must be paid in **cash** (not from ITC), and the recipient can usually "
            "claim it back as ITC if otherwise eligible."
        ),
    ),
    KnowledgeEntry(
        id="e_invoicing",
        title="E-invoicing and e-way bills",
        category="Invoicing",
        keywords=("e-invoice", "einvoice", "e invoice", "irn", "e-way bill", "eway bill", "ewaybill", "invoice registration portal", "qr code"),
        content=(
            "- **E-invoicing:** businesses with aggregate turnover above the notified limit (currently "
            "₹5 crore in any year since 2017-18) must report B2B invoices to the **Invoice Registration "
            "Portal**, which returns an **IRN** and signed **QR code**.\n"
            "- **E-way bill:** generally required for movement of goods worth more than **₹50,000** "
            "(some states have different intra-state limits), generated on ewaybillgst.gov.in.\n\n"
            "Limits are revised by notification - confirm the current applicability."
        ),
        source="https://einvoice.gst.gov.in",
    ),
    KnowledgeEntry(
        id="late_fee_interest",
        title="Late fees and interest",
        category="Filing",
        keywords=("late fee", "late fees", "penalty", "interest", "delay", "missed deadline", "late filing", "fine", "file late"),
        content=(
            "If a return is filed late:\n\n"
            "- A **late fee per day** of delay applies (lower for nil returns), subject to a cap. The "
            "Government has rationalised these amounts several times, so check the current figures.\n"
            "- **Interest** (generally **18% per annum** under Section 50) is charged on tax paid late, "
            "calculated on the net cash liability.\n"
            "- Repeated non-filing can lead to blocking of e-way bills and even cancellation of registration.\n\n"
            "Use the Reminders page to track due dates and avoid these costs."
        ),
        related=("filing_due_dates",),
    ),
    KnowledgeEntry(
        id="gst_rates",
        title="GST rate slabs",
        category="Basics",
        keywords=("rate", "rates", "slab", "slabs", "gst rate", "5%", "18%", "12%", "28%", "40%", "tax rate", "percentage", "gst 2.0", "rate rationalisation"),
        content=(
            "GST rates are set per item by **HSN/SAC** through Government notification.\n\n"
            "- Following the **GST Council's rate rationalisation effective 22 September 2025**, most "
            "goods and services fall under **5%** (merit rate) or **18%** (standard rate), with a "
            "**40%** special rate for specified luxury and sin goods.\n"
            "- Special rates also exist: **0%** (exempt/nil-rated items), **0.25%** (rough precious "
            "stones), **3%** (gold, silver, jewellery).\n"
            "- 12% and 28% slabs existed earlier; check whether any transitional rate applies to your item.\n\n"
            "Always look up the exact rate for your HSN/SAC on cbic-gst.gov.in before invoicing."
        ),
        related=("hsn_sac", "cgst_sgst_igst"),
    ),
    KnowledgeEntry(
        id="hsn_sac",
        title="HSN and SAC codes",
        category="Invoicing",
        keywords=("hsn", "sac", "hsn code", "sac code", "classification", "harmonized system", "service accounting code"),
        content=(
            "- **HSN** (Harmonised System of Nomenclature) classifies **goods**.\n"
            "- **SAC** (Services Accounting Code) classifies **services**.\n\n"
            "The code decides the applicable GST rate. Invoices must show HSN/SAC - typically "
            "**4 digits** for turnover up to ₹5 crore and **6 digits** above that (as notified)."
        ),
    ),
    KnowledgeEntry(
        id="place_of_supply",
        title="Place of supply",
        category="Basics",
        keywords=("place of supply", "pos", "which state", "destination", "location of supplier", "supply location"),
        content=(
            "The **place of supply** decides whether a transaction is intra-state (CGST + SGST) or "
            "inter-state (IGST).\n\n"
            "- **Goods:** generally where movement of goods terminates for delivery to the recipient.\n"
            "- **Services:** generally the location of the registered recipient; special rules apply to "
            "services like transport, events and immovable property.\n\n"
            "Supplier location and place of supply in the **same state → CGST + SGST**; "
            "**different states → IGST**."
        ),
        related=("cgst_sgst_igst",),
    ),
    KnowledgeEntry(
        id="record_keeping",
        title="Record keeping and receipts",
        category="Records",
        keywords=("records", "record keeping", "receipts", "bills", "documents", "how long", "retain", "books of accounts", "keep records", "store receipts"),
        content=(
            "Registered persons must maintain books of accounts and records at their principal place "
            "of business - including invoices, bills of supply, credit/debit notes, receipts and "
            "payment vouchers.\n\n"
            "- Records must generally be kept for **72 months (6 years)** from the due date of the "
            "annual return for that year (Section 36, CGST Act).\n"
            "- Electronic records are allowed.\n\n"
            "Use the **Receipts** page to upload and categorise expense receipts so they are easy to "
            "find for ITC claims and audits."
        ),
        related=("input_tax_credit",),
    ),
    KnowledgeEntry(
        id="assistant_scope",
        title="What this assistant can and cannot do",
        category="About",
        keywords=("can you file", "file my return", "file gst", "submit return", "what can you do", "help", "capabilities", "pay gst", "file for me"),
        content=(
            "**I can:** explain GST concepts, calculate CGST/SGST/IGST exactly, help you track filing "
            "reminders and organise receipts.\n\n"
            "**I cannot:** file returns, make payments, log in to the GST portal, or give "
            "professional tax/legal advice. File returns yourself on **gst.gov.in** or through your "
            "Chartered Accountant / GST practitioner."
        ),
        source="https://www.gst.gov.in",
    ),
)

_BY_ID = {entry.id: entry for entry in KNOWLEDGE_BASE}
_WORD_RE = re.compile(r"[a-z0-9%\-]+")
_STOPWORDS = {
    "a", "an", "the", "is", "are", "what", "how", "do", "does", "i", "my", "me", "to", "of",
    "for", "in", "on", "and", "or", "can", "you", "about", "tell", "please", "explain", "gst",
    "it", "be", "should", "with", "when", "which", "who", "we", "our", "need",
}


def get_entry(entry_id: str) -> KnowledgeEntry | None:
    return _BY_ID.get(entry_id)


def categories() -> list[str]:
    return sorted({e.category for e in KNOWLEDGE_BASE})


def _normalize(text: str) -> str:
    """Lowercase, strip punctuation and join letter-digit codes ("GSTR-1" -> "gstr1").

    The result is padded with spaces so ``f" {phrase} " in text`` is a whole-word match.
    """
    text = re.sub(r"[^a-z0-9%]+", " ", text.lower())
    text = re.sub(r"\b(gstr|cmp|reg|pmt|rule) (\d{1,2}[a-z]?)\b", r"\1\2", text)
    return " " + " ".join(text.split()) + " "


def _tokens(text: str) -> set[str]:
    return {w for w in _WORD_RE.findall(text.lower()) if w not in _STOPWORDS and len(w) > 1}


def search(query: str, limit: int = 3, min_score: float = 2.0) -> list[tuple[KnowledgeEntry, float]]:
    """Rank entries by keyword-phrase and token overlap with the query.

    Phrase hits (e.g. "reverse charge") weigh more than single-token overlap.
    Returns ``(entry, score)`` pairs above ``min_score``, best first.
    """
    q_norm = _normalize(query)
    q_tokens = _tokens(q_norm)

    results: list[tuple[KnowledgeEntry, float]] = []
    for entry in KNOWLEDGE_BASE:
        score = 0.0
        for kw in entry.keywords:
            kw_norm = _normalize(kw)
            if kw_norm in q_norm:
                score += 3.0 if kw_norm.count(" ") > 2 else 2.0  # multi-word phrase weighs more
        entry_tokens = _tokens(_normalize(entry.title + " " + " ".join(entry.keywords)))
        score += 0.5 * len(q_tokens & entry_tokens)
        if score >= min_score:
            results.append((entry, score))
    results.sort(key=lambda pair: pair[1], reverse=True)
    return results[:limit]


def best_match(query: str) -> KnowledgeEntry | None:
    hits = search(query, limit=1)
    return hits[0][0] if hits else None
