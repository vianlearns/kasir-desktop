from __future__ import annotations

import os
from pathlib import Path


APP_NAME = "Kasir Desktop"
APP_VERSION = "1.0.0"


def data_directory() -> Path:
    """Return a per-user data directory, outside the source checkout."""
    root = os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")
    path = Path(root) / "KasirDesktop"
    path.mkdir(parents=True, exist_ok=True)
    return path


DATABASE_PATH = data_directory() / "kasir.db"

