"""Runtime settings, read from environment variables."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path


def default_data_dir() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "atjournal"
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "atjournal"


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    contact_email: str
    openalex_api_key: str
    export_dir: Path = Path.home() / "Downloads"
    timeout: float = 20.0

    @property
    def db_path(self) -> Path:
        return self.data_dir / "atjournal.sqlite3"

    @property
    def user_agent(self) -> str:
        ua = "atjournal/0.1"
        if self.contact_email:
            ua += f" mailto:{self.contact_email}"
        return ua


def load_settings() -> Settings:
    data_dir = Path(os.environ.get("ATJOURNAL_DATA_DIR") or default_data_dir())
    return Settings(
        data_dir=data_dir,
        contact_email=os.environ.get("CONTACT_EMAIL", "").strip(),
        openalex_api_key=os.environ.get("OPENALEX_API_KEY", "").strip(),
        export_dir=Path(os.environ.get("ATJOURNAL_EXPORT_DIR") or Path.home() / "Downloads"),
    )
