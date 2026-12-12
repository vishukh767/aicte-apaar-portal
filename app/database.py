import sqlite3
from contextlib import contextmanager
from pathlib import Path
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, declarative_base
from app.config import DATABASE_URL, DB_PATH, BASE_DIR

# Ensure WAL mode and foreign key enforcement on every SQLite connection
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
    echo=False
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db_connection() -> sqlite3.Connection:
    """Returns a raw sqlite3 connection with WAL mode and row factory."""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def db_session():
    """Context manager for SQLAlchemy session with automatic commit/rollback."""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_db():
    """FastAPI dependency for yielding database session."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def init_db(schema_file: Path = None, drop_existing: bool = False):
    """Initializes tables and indexes using schema.sql exactly from spec 05."""
    if schema_file is None:
        schema_file = BASE_DIR / "app" / "schema.sql"
    with open(schema_file, "r", encoding="utf-8") as f:
        ddl = f.read()

    conn = get_db_connection()
    try:
        if drop_existing:
            conn.execute("DROP VIEW IF EXISTS v_director_overview;")
            conn.execute("DROP VIEW IF EXISTS v_director_by_state;")
            tables = [
                "case_decisions", "cases", "duplicate_links", "validation_results",
                "students", "batches", "programs", "users", "institutions",
                "rules", "message_catalog", "audit_log"
            ]
            for t in tables:
                conn.execute(f"DROP TABLE IF EXISTS {t};")
        conn.executescript(ddl)
        conn.commit()
    finally:
        conn.close()
