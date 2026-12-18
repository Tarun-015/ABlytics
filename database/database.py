import os
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


BASE_DIR = Path(__file__).resolve().parent.parent

DATABASE_PATH = BASE_DIR / "ablytics.db"

# Override with any SQLAlchemy URL (e.g. a hosted Postgres) via the
# ABLYTICS_DATABASE_URL environment variable. Note: on Streamlit Community
# Cloud the local SQLite file is wiped whenever the app restarts.
DATABASE_URL = os.environ.get("ABLYTICS_DATABASE_URL", f"sqlite:///{DATABASE_PATH}")


engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
)


SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False
)
