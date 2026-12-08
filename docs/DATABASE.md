# Database Design

SQLite file at `DATABASE_PATH` (default `data/compliance.db`, git-ignored).
Created automatically on first run, or with `python scripts/init_db.py`.
Schema version is stored in `PRAGMA user_version` (currently **1**).

## Entity relationships

```
businesses 1 ──< receipts
           1 ──< reminders
           1 ──< conversations
           1 ──< activity_log
```

All child tables reference `businesses(id)` with `ON DELETE CASCADE`.
`PRAGMA foreign_keys = ON` is set on every connection.

## Tables

### `businesses`
| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | autoincrement |
| name | TEXT NOT NULL | |
| gstin | TEXT UNIQUE | validated: format, state code, checksum |
| state | TEXT | derived from GSTIN if not given |
| business_type | TEXT | Proprietorship, LLP, … |
| filing_frequency | TEXT | CHECK in ('Monthly','Quarterly (QRMP)','Composition') |
| email | TEXT | |
| created_at / updated_at | TEXT | `datetime('now')` (UTC) |

A default "My Business" row is created on first start.

### `receipts`
| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| business_id | INTEGER FK | |
| vendor_name | TEXT NOT NULL | |
| receipt_date | TEXT NOT NULL | ISO `YYYY-MM-DD` (sortable as text) |
| amount_paise | INTEGER NOT NULL | CHECK ≥ 0 — money as integer paise |
| gst_paise | INTEGER NOT NULL | CHECK ≥ 0, ≤ amount (validated in service) |
| category | TEXT NOT NULL | from a fixed list |
| notes | TEXT | |
| original_filename | TEXT | sanitised display name only |
| stored_filename | TEXT UNIQUE | `<uuid4>.<ext>` inside `UPLOAD_DIR` |
| file_size | INTEGER | bytes |
| mime_type | TEXT | from validated extension + signature |
| created_at | TEXT | |

Indexes: `(business_id, receipt_date)`, `(business_id, category)`.

### `reminders`
| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| business_id | INTEGER FK | |
| title | TEXT NOT NULL | ≤ 120 chars |
| description | TEXT | ≤ 500 chars |
| category | TEXT | GSTR-1, GSTR-3B, CMP-08, … |
| due_date | TEXT NOT NULL | ISO date |
| priority | TEXT | CHECK in ('Low','Medium','High') |
| status | TEXT | CHECK in ('pending','completed') |
| completed_at | TEXT | set when completed, cleared when reopened |
| created_at / updated_at | TEXT | |

Index: `(business_id, status, due_date)` — serves the "upcoming pending" query.

### `conversations`
| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | ordering of messages |
| business_id | INTEGER FK | |
| session_id | TEXT | one per conversation (uuid4 hex) |
| role | TEXT | CHECK in ('user','assistant') |
| content | TEXT | ≤ 8000 chars |
| source | TEXT | ai / knowledge_base / calculator / fallback |
| input_mode | TEXT | CHECK in ('text','voice') |
| created_at | TEXT | |

Index: `(business_id, session_id, id)`.

### `activity_log`
| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| business_id | INTEGER FK | |
| action | TEXT | Added, Edited, Completed, Uploaded, Deleted, … |
| entity_type | TEXT | reminder, receipt, business profile |
| entity_id | INTEGER | |
| details | TEXT | ≤ 300 chars |
| created_at | TEXT | |

Activity rows are written **in the same transaction** as the change they describe,
so the feed can never disagree with the data.

## Integrity & safety

- All queries use **parameter binding** (`?`), never string formatting of user input
  (tested with an SQL-injection string).
- `Database.connect()` commits on success and rolls back on any exception;
  SQLite errors are logged and re-raised as `StorageError` with a user-safe message.
- Deleting a receipt removes the stored file as well; a failed insert removes a
  file that was already written (no orphans).

## Inspecting the data

```powershell
.\.venv\Scripts\python.exe -c "import sqlite3; c=sqlite3.connect('data/compliance.db'); print(c.execute('select id,title,due_date,status from reminders').fetchall())"
```
