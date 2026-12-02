"""Local preferences and manual review status."""

from contextlib import closing
from datetime import datetime
import os
from pathlib import Path
import sqlite3

import yaml

from douyinsearch.models import BEIJING


def data_directory() -> Path:
    base = os.environ.get("LOCALAPPDATA")
    return Path(base if base else Path.home() / "AppData" / "Local") / "DouyinSearch"


class AppStorage:
    def __init__(self, directory: Path) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        self.preferences_path = directory / "preferences.yaml"
        self.database_path = directory / "review.sqlite3"
        self.browser_profile = directory / "browser-profile"
        with closing(sqlite3.connect(self.database_path)) as connection, connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS reviews (identity TEXT PRIMARY KEY, reviewed_at TEXT NOT NULL)"
            )

    def load_preferences(self) -> dict:
        if not self.preferences_path.exists():
            return {}
        with self.preferences_path.open(encoding="utf-8") as file:
            data = yaml.safe_load(file)
        return data if isinstance(data, dict) else {}

    def save_preferences(self, values: dict) -> None:
        temp = self.preferences_path.with_suffix(".tmp")
        with temp.open("w", encoding="utf-8") as file:
            yaml.safe_dump(values, file, allow_unicode=True, sort_keys=False)
        temp.replace(self.preferences_path)

    def reviewed(self) -> set[str]:
        with closing(sqlite3.connect(self.database_path)) as connection:
            return {identity for (identity,) in connection.execute("SELECT identity FROM reviews")}

    def set_reviewed(self, identity: str, reviewed: bool) -> None:
        with closing(sqlite3.connect(self.database_path)) as connection, connection:
            if reviewed:
                connection.execute(
                    "INSERT OR REPLACE INTO reviews (identity, reviewed_at) VALUES (?, ?)",
                    (identity, datetime.now(BEIJING).isoformat()),
                )
            else:
                connection.execute("DELETE FROM reviews WHERE identity = ?", (identity,))
