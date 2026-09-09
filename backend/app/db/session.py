import logging
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()
db_url = settings.database_url

def create_db_engine():
    connect_args = {}
    if db_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    elif "postgres" in db_url:
        connect_args["connect_timeout"] = 2
    
    try:
        eng = create_engine(db_url, pool_pre_ping=True, connect_args=connect_args)
        # Test connection
        with eng.connect() as conn:
            pass
        return eng
    except Exception as exc:
        logger.warning(f"Could not connect to configured DB ({db_url}): {exc}. Falling back to local SQLite database.")
        sqlite_url = "sqlite:///./screening.db"
        eng = create_engine(sqlite_url, pool_pre_ping=True, connect_args={"check_same_thread": False})
        return eng

engine = create_db_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def get_db() -> Generator[Session, None, None]:
    database = SessionLocal()
    try:
        yield database
    finally:
        database.close()