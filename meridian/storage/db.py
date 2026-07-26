import logging
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from meridian.config import settings

logger = logging.getLogger("meridian.storage.db")

Base = declarative_base()

# SQLite engine configuration
engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if settings.database_url.startswith("sqlite") else {},
    echo=False,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    """Initialize database tables."""
    logger.info(f"Initializing database tables ({settings.database_url})...")
    Base.metadata.create_all(bind=engine)


def get_db_session() -> Session:
    """Provide a database session."""
    session = SessionLocal()
    try:
        return session
    finally:
        pass
