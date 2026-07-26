import os
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from meridian.config import settings
import meridian.storage.db
from meridian.storage.db import Base


# Enforce test database URL before any test module initializes
TEST_DATABASE_URL = "sqlite:///:memory:"
settings.database_url = TEST_DATABASE_URL

# Global isolated test engine with StaticPool so all threads/sessions share the in-memory DB
test_engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
    echo=False,
)
test_session_local = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

# Re-bind module-level engine and SessionLocal in meridian.storage.db
meridian.storage.db.engine = test_engine
meridian.storage.db.SessionLocal = test_session_local


@pytest.fixture(autouse=True)
def setup_db():
    """Function-scoped fixture to reset in-memory database tables for each test."""
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    session = test_session_local()
    try:
        yield session
    finally:
        session.close()
