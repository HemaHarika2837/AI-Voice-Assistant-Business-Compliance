"""Business profile (name, GSTIN, state, filing frequency)."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from ..database import Database
from ..exceptions import NotFoundError, ValidationError
from ..validators import (
    GST_STATE_CODES,
    INDIAN_STATES,
    clean_text,
    validate_choice,
    validate_email,
    validate_gstin,
)
from .activity_service import ActivityService

logger = logging.getLogger(__name__)

FILING_FREQUENCIES = ("Monthly", "Quarterly (QRMP)", "Composition")
BUSINESS_TYPES = (
    "Proprietorship", "Partnership", "LLP", "Private Limited", "Public Limited", "Other",
)


@dataclass(frozen=True)
class Business:
    id: int
    name: str
    gstin: str | None
    state: str | None
    business_type: str | None
    filing_frequency: str
    email: str | None
    created_at: str
    updated_at: str


class BusinessService:
    def __init__(self, db: Database, business_id: int, activity: ActivityService):
        self.db = db
        self.business_id = business_id
        self.activity = activity

    def get(self) -> Business:
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM businesses WHERE id = ?", (self.business_id,)
            ).fetchone()
        if row is None:
            raise NotFoundError("Business profile not found.")
        return Business(**dict(row))

    def update(
        self,
        *,
        name: str,
        gstin: str | None = None,
        state: str | None = None,
        business_type: str | None = None,
        filing_frequency: str = "Monthly",
        email: str | None = None,
    ) -> Business:
        clean_name = clean_text(name, "Business name", max_length=120)
        clean_gstin = validate_gstin(gstin)
        clean_state = None
        if state:
            clean_state = validate_choice(state, INDIAN_STATES, "State")
        if clean_gstin and clean_state and GST_STATE_CODES[clean_gstin[:2]] != clean_state:
            raise ValidationError(
                f"GSTIN state code {clean_gstin[:2]} belongs to "
                f"{GST_STATE_CODES[clean_gstin[:2]]}, not {clean_state}."
            )
        if clean_gstin and not clean_state:
            clean_state = GST_STATE_CODES[clean_gstin[:2]]
        clean_type = validate_choice(business_type, BUSINESS_TYPES, "Business type") if business_type else None
        frequency = validate_choice(filing_frequency, FILING_FREQUENCIES, "Filing frequency")
        clean_email = validate_email(email)

        with self.db.connect() as conn:
            conn.execute(
                "UPDATE businesses SET name = ?, gstin = ?, state = ?, business_type = ?, "
                "filing_frequency = ?, email = ?, updated_at = datetime('now') WHERE id = ?",
                (clean_name, clean_gstin, clean_state, clean_type, frequency, clean_email,
                 self.business_id),
            )
            self.activity.log("Updated", "business profile", self.business_id, clean_name, conn=conn)
        logger.info("Business profile updated")
        return self.get()
