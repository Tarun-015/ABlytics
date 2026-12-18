import os
import sys
import tempfile
from pathlib import Path

# Make the project importable and point the database at a throwaway file
# BEFORE any project module creates its SQLAlchemy engine.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["ABLYTICS_DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"
os.environ.setdefault("ABLYTICS_SAVE_HISTORY", "0")
