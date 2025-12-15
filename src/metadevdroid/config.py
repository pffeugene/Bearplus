from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    data_dir: Path

    @property
    def sqlite_path(self) -> Path:
        return self.data_dir / "artifacts.sqlite3"


def get_settings() -> Settings:
    data_dir = Path(os.getenv("METADEVDROID_DATA_DIR", ".metadevdroid")).resolve()
    return Settings(data_dir=data_dir)
