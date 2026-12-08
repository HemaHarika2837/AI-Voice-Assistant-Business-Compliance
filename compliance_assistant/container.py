"""Composition root: builds every service from ``Settings`` in one place.

Keeping construction here (and out of the UI) means tests can create a fully
wired app against a temporary database with one call.
"""

from __future__ import annotations

from dataclasses import dataclass

from .config import Settings
from .database import Database
from .logging_config import setup_logging
from .services.activity_service import ActivityService
from .services.ai_service import AIService
from .services.business_service import BusinessService
from .services.conversation_service import ConversationService
from .services.receipt_service import ReceiptService
from .services.reminder_service import ReminderService
from .services.voice_service import VoiceService


@dataclass
class AppContainer:
    settings: Settings
    db: Database
    business_id: int
    activity: ActivityService
    business: BusinessService
    reminders: ReminderService
    receipts: ReceiptService
    conversations: ConversationService
    ai: AIService
    voice: VoiceService


def build_container(settings: Settings, ai: AIService | None = None) -> AppContainer:
    setup_logging(settings.log_dir, settings.log_level)
    db = Database(settings.database_path)
    business_id = db.initialize()
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    activity = ActivityService(db, business_id)
    return AppContainer(
        settings=settings,
        db=db,
        business_id=business_id,
        activity=activity,
        business=BusinessService(db, business_id, activity),
        reminders=ReminderService(db, business_id, activity),
        receipts=ReceiptService(db, business_id, settings.upload_dir, settings.max_upload_bytes, activity),
        conversations=ConversationService(db, business_id),
        ai=ai if ai is not None else AIService.from_settings(settings),
        voice=VoiceService(settings.speech_language),
    )
