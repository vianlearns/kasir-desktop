from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from .config import DATABASE_PATH
from .models import Base, Category, Setting

engine = create_engine(f"sqlite:///{DATABASE_PATH.as_posix()}", connect_args={"check_same_thread": False})


@event.listens_for(engine, "connect")
def _sqlite_pragmas(connection, _record):
    cursor = connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.close()


SessionLocal = sessionmaker(bind=engine, expire_on_commit=False, class_=Session)


@contextmanager
def session_scope():
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def initialize_database() -> None:
    Base.metadata.create_all(engine)
    # Lightweight forward migration for databases created by earlier builds.
    with engine.begin() as connection:
        columns = {row[1] for row in connection.exec_driver_sql("PRAGMA table_info(users)")}
        if "pin_hash" not in columns:
            connection.exec_driver_sql("ALTER TABLE users ADD COLUMN pin_hash VARCHAR(255)")
    with session_scope() as session:
        defaults = {
            "store_name": "Toko Saya",
            "store_address": "",
            "store_phone": "",
            "tax_enabled": "false",
            "tax_rate": "0",
            "receipt_note": "Terima kasih telah berbelanja",
        }
        for key, value in defaults.items():
            if session.get(Setting, key) is None:
                session.add(Setting(key=key, value=value))
        if not session.query(Category).filter_by(name="Umum").first():
            session.add(Category(name="Umum"))


def backup_database(destination: str | Path) -> None:
    """Create a consistent SQLite backup, including committed WAL data."""
    dest = Path(destination)
    dest.parent.mkdir(parents=True, exist_ok=True)
    source = sqlite3.connect(str(DATABASE_PATH), timeout=15)
    target = sqlite3.connect(str(dest), timeout=15)
    try:
        source.backup(target)
        result = target.execute("PRAGMA quick_check").fetchone()
        if not result or result[0] != "ok":
            raise ValueError("Pemeriksaan backup gagal.")
    finally:
        target.close()
        source.close()


def restore_database(source_path: str | Path) -> None:
    """Validate a backup and replace the active database atomically."""
    import os
    import tempfile

    source_path = Path(source_path)
    if source_path.resolve() == DATABASE_PATH.resolve():
        raise ValueError("Pilih file backup yang berbeda dari database aktif.")
    check = sqlite3.connect(f"file:{source_path.as_posix()}?mode=ro", uri=True)
    try:
        result = check.execute("PRAGMA quick_check").fetchone()
        tables = {row[0] for row in check.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        required = {"users", "products", "sales", "sale_items", "store_settings", "categories", "shifts", "refunds", "refund_items", "inventory_movements", "expenses", "purchases", "purchase_items", "suppliers", "audit_logs"}
        if not result or result[0] != "ok" or not required.issubset(tables):
            raise ValueError("File bukan backup Kasir Desktop yang valid.")
    finally:
        check.close()

    with engine.begin() as connection:
        connection.exec_driver_sql("PRAGMA wal_checkpoint(TRUNCATE)")
    engine.dispose()
    for suffix in ("-wal", "-shm"):
        sidecar = Path(str(DATABASE_PATH) + suffix)
        if sidecar.exists():
            sidecar.unlink()
    fd, temp_name = tempfile.mkstemp(prefix="kasir-restore-", suffix=".db", dir=str(DATABASE_PATH.parent))
    os.close(fd)
    try:
        src = sqlite3.connect(f"file:{source_path.as_posix()}?mode=ro", uri=True)
        dest = sqlite3.connect(temp_name)
        try:
            src.backup(dest)
            result = dest.execute("PRAGMA quick_check").fetchone()
            if not result or result[0] != "ok":
                raise ValueError("Backup tidak lolos pemeriksaan integritas.")
        finally:
            dest.close()
            src.close()
        os.replace(temp_name, DATABASE_PATH)
    finally:
        if os.path.exists(temp_name):
            os.remove(temp_name)

