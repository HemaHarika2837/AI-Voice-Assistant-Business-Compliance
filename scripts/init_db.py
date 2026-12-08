"""Initialise (or verify) the SQLite database.

Usage:  python scripts/init_db.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from compliance_assistant.config import load_settings  # noqa: E402
from compliance_assistant.database import Database  # noqa: E402
from compliance_assistant.logging_config import setup_logging  # noqa: E402


def main() -> None:
    settings = load_settings()
    setup_logging(settings.log_dir, settings.log_level)
    db = Database(settings.database_path)
    business_id = db.initialize()
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    print(f"Database ready: {settings.database_path}")
    print(f"Schema version: {db.schema_version()}  | default business id: {business_id}")
    for table, count in db.table_counts().items():
        print(f"  {table:<14} {count:>5} rows")


if __name__ == "__main__":
    main()
