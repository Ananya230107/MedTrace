import os
from .store import RecordStore

# Use environment variable MEDTRACE_DB_PATH to point to a SQLite DB for testing.
# If not set, fallback to the default location used by RecordStore.
_db_path = os.getenv("MEDTRACE_DB_PATH")
store = RecordStore(_db_path) if _db_path else RecordStore()
