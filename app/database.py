"""Database connection."""

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

# SQLite needs no setup. For MySQL, set DATABASE_URL, for example:
# mysql+pymysql://user:password@localhost:3306/routes
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./routes.db")

# SQLite only: allow a connection to be used from FastAPI's worker threads.
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    """Every table class inherits from this."""


def get_db():
    """Open one session per request and always close it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
