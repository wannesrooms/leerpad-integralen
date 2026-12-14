"""Eigen vragen van leraren: een apart bestand data/eigen_vragen.json.

Apart van data/questions.json, zodat het lerarenscherm nooit in jouw goedgekeurde
vragenbank schrijft (en niet botst met beheer.py). Zelfde formaat als questions.json:
{"questions": [ ... ]}, dus je kunt een goede eigen vraag later met de hand overzetten.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from model.questions import OwnQuestionRepository


class JsonQuestionStore(OwnQuestionRepository):
    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)
        self._lock = threading.Lock()  # Streamlit: elke browser in een andere thread

    def version(self) -> int:
        """Verandert telkens het bestand verandert (ook als een ander programma schrijft)."""
        return self._path.stat().st_mtime_ns if self._path.exists() else 0

    def records(self) -> list[dict[str, Any]]:
        if not self._path.exists():
            return []
        return json.loads(self._path.read_text(encoding="utf-8")).get("questions", [])

    def add(self, record: dict[str, Any]) -> None:
        with self._lock:
            records = self.records()
            if any(r["id"] == record["id"] for r in records):
                raise ValueError(f"De id '{record['id']}' bestaat al.")
            self._write([*records, record])

    def update(self, record: dict[str, Any]) -> None:
        with self._lock:
            records = self.records()
            ids = [r["id"] for r in records]
            if record["id"] not in ids:
                raise KeyError(record["id"])
            records[ids.index(record["id"])] = record
            self._write(records)

    def delete(self, question_id: str) -> None:
        with self._lock:
            self._write([r for r in self.records() if r["id"] != question_id])

    def _write(self, records: list[dict[str, Any]]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps({"questions": records}, ensure_ascii=False, indent=2) + "\n"
        self._path.write_text(text, encoding="utf-8")

