from __future__ import annotations

import os
import sqlite3
import tempfile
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
    with engine.begin() as connection:
        _migrate_connection(connection)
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


def _migrate_connection(connection) -> None:
    """Apply additive migrations needed by databases from earlier builds."""
    migrations = {
        "users": ("pin_hash", "VARCHAR(255)"),
        "refunds": ("shift_id", "INTEGER REFERENCES shifts(id)"),
        "sales": ("voided_at", "DATETIME"),
    }
    for table, (column, definition) in migrations.items():
        query = f"PRAGMA table_info({table})"
        result = connection.exec_driver_sql(query) if hasattr(connection, "exec_driver_sql") else connection.execute(query)
        columns = {row[1] for row in result}
        if columns and column not in columns:
            query = f"ALTER TABLE {table} ADD COLUMN {column} {definition}"
            if hasattr(connection, "exec_driver_sql"):
                connection.exec_driver_sql(query)
            else:
                connection.execute(query)
            if table == "sales":
                query = """UPDATE sales
                           SET voided_at = COALESCE(
                               (SELECT MAX(created_at) FROM audit_logs
                                WHERE action = 'Transaksi di-void'
                                  AND detail LIKE sales.number || '%'),
                               created_at)
                           WHERE status = 'Void' AND voided_at IS NULL"""
                if hasattr(connection, "exec_driver_sql"):
                    connection.exec_driver_sql(query)
                else:
                    connection.execute(query)


def _validate_connection(connection) -> None:
    integrity = connection.execute("PRAGMA quick_check").fetchone()
    if not integrity or integrity[0] != "ok":
        raise ValueError("File database tidak lolos pemeriksaan integritas.")
    foreign_key_errors = connection.execute("PRAGMA foreign_key_check").fetchall()
    if foreign_key_errors:
        raise ValueError("File database memiliki relasi yang tidak valid.")

    for table in Base.metadata.sorted_tables:
        columns = {row[1] for row in connection.execute(f"PRAGMA table_info({table.name})")}
        expected = {column.name for column in table.columns}
        missing = expected - columns
        if missing:
            raise ValueError(f"Tabel {table.name} tidak lengkap; kolom hilang: {', '.join(sorted(missing))}.")


def backup_database(destination: str | Path) -> None:
    """Create a consistent SQLite backup, including committed WAL data."""
    dest = Path(destination)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.resolve() == DATABASE_PATH.resolve():
        raise ValueError("Lokasi backup harus berbeda dari database aktif.")
    fd, temp_name = tempfile.mkstemp(prefix="kasir-backup-", suffix=".db", dir=str(dest.parent))
    os.close(fd)
    try:
        source = sqlite3.connect(str(DATABASE_PATH), timeout=15)
        target = sqlite3.connect(temp_name, timeout=15)
        try:
            source.backup(target)
            _validate_connection(target)
        finally:
            target.close()
            source.close()
        os.replace(temp_name, dest)
    finally:
        if os.path.exists(temp_name):
            os.remove(temp_name)


def restore_database(source_path: str | Path) -> None:
    """Validate a backup and replace the active database atomically."""
    source_path = Path(source_path)
    if source_path.resolve() == DATABASE_PATH.resolve():
        raise ValueError("Pilih file backup yang berbeda dari database aktif.")
    if not source_path.is_file():
        raise ValueError("File backup tidak ditemukan.")
    check = sqlite3.connect(source_path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        tables = {row[0] for row in check.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        required = {table.name for table in Base.metadata.sorted_tables}
        if not required.issubset(tables):
            raise ValueError("File bukan backup Kasir Desktop yang valid.")
        integrity = check.execute("PRAGMA quick_check").fetchone()
        if not integrity or integrity[0] != "ok":
            raise ValueError("File backup tidak lolos pemeriksaan integritas.")
    finally:
        check.close()

    fd, temp_name = tempfile.mkstemp(prefix="kasir-restore-", suffix=".db", dir=str(DATABASE_PATH.parent))
    os.close(fd)
    try:
        src = sqlite3.connect(source_path.resolve().as_uri() + "?mode=ro", uri=True)
        dest = sqlite3.connect(temp_name)
        try:
            src.backup(dest)
            _migrate_connection(dest)
            _validate_connection(dest)
        finally:
            dest.close()
            src.close()

        with engine.begin() as connection:
            connection.exec_driver_sql("PRAGMA wal_checkpoint(TRUNCATE)")
        engine.dispose()
        for suffix in ("-wal", "-shm"):
            sidecar = Path(str(DATABASE_PATH) + suffix)
            if sidecar.exists():
                sidecar.unlink()
        os.replace(temp_name, DATABASE_PATH)
    finally:
        if os.path.exists(temp_name):
            os.remove(temp_name)

