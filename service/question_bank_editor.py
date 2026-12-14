"""Beheer van de vragenbank (data/questions.json) voor de ontwikkelaar.

Werkt rechtstreeks op de ruwe JSON-records (dicts), zodat een aanpassing
precies zo in het bestand terechtkomt als je ze typt. Elke wijziging wordt
eerst gevalideerd met dezelfde JsonImporter als de site: wat hier opgeslagen
raakt, kan de site dus ook inlezen.

Status per vraag (extra veld "status" in de JSON; de importer negeert het):
    te controleren  (standaard), goedgekeurd, aan te passen
"""

from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path
from typing import Any

from importing import BuildContext, JsonImporter, QuestionImportError
from model.mathexpr import SympyExpression, check_answer
from model.methods import MethodCatalog
from model.questions import ExpressionStep, Question
from service.review import AnswerCheck, ReviewSource

STATUSES = ("te controleren", "goedgekeurd", "aan te passen")
DEFAULT_STATUS = STATUSES[0]


class QuestionBankEditor(ReviewSource):
    def __init__(self, path: str | Path, catalog: MethodCatalog) -> None:
        self._path = Path(path)
        self._catalog = catalog
        self._importer = JsonImporter(BuildContext(catalog, SympyExpression.from_latex))
        self._data: dict[str, Any] = json.loads(self._path.read_text(encoding="utf-8"))
        self._backup_made = False

    # --- lezen ---

    def catalog(self) -> MethodCatalog:
        return self._catalog

    def ids(self) -> list[str]:
        return [record["id"] for record in self._records()]

    def get(self, question_id: str) -> dict[str, Any]:
        """Een kopie: aanpassen gebeurt enkel via update()."""
        return copy.deepcopy(self._records()[self._index(question_id)])

    def status(self, question_id: str) -> str:
        return self._records()[self._index(question_id)].get("status", DEFAULT_STATUS)

    def statuses(self) -> tuple[str, ...]:
        return STATUSES

    def count_by_status(self) -> dict[str, int]:
        counts = dict.fromkeys(STATUSES, 0)
        for record in self._records():
            counts[record.get("status", DEFAULT_STATUS)] += 1
        return counts

    # --- controleren ---

    def build(self, record: dict[str, Any]) -> Question:
        """Bouwt de vraag zoals de site dat doet. Gooit QuestionImportError bij een fout."""
        return self._importer.parse(json.dumps({"questions": [record]}))[0]

    def check(self, record: dict[str, Any]) -> list[AnswerCheck]:
        """Controleert elk verwacht antwoord: primitieve, waarde of oppervlakte."""
        question = self.build(record)
        results = []
        for number, (step, raw) in enumerate(zip(question.steps(), record["steps"]), start=1):
            if isinstance(step, ExpressionStep):
                results.append(AnswerCheck(number, raw["expected"],
                                           check_answer(question.integral, step.expected)))
        return results

    # --- wijzigen (elke wijziging wordt meteen opgeslagen) ---

    def update(self, question_id: str, record: dict[str, Any]) -> None:
        """Vervangt een vraag. De id mag wijzigen, maar niet naar een bestaande id."""
        index = self._index(question_id)
        new_id = record.get("id")
        if new_id != question_id and new_id in self.ids():
            raise QuestionImportError(f"De id '{new_id}' bestaat al.")
        self.build(record)  # valideren vóór we iets aanraken
        record = copy.deepcopy(record)
        record.setdefault("status", self._records()[index].get("status", DEFAULT_STATUS))
        self._records()[index] = record
        self._save()

    def set_status(self, question_id: str, status: str) -> None:
        if status not in STATUSES:
            raise ValueError(f"Onbekende status '{status}'.")
        self._records()[self._index(question_id)]["status"] = status
        self._save()

    def approve(self, question_id: str) -> None:
        self.set_status(question_id, "goedgekeurd")

    def send_back(self, question_id: str, note: str = "") -> None:
        self.set_status(question_id, "aan te passen")

    def remove(self, question_id: str) -> None:
        self.delete(question_id)

    def delete(self, question_id: str) -> None:
        del self._records()[self._index(question_id)]
        self._save()

    # --- intern ---

    def _records(self) -> list[dict[str, Any]]:
        return self._data["questions"]

    def _index(self, question_id: str) -> int:
        for index, record in enumerate(self._records()):
            if record["id"] == question_id:
                return index
        raise KeyError(f"Geen vraag met id '{question_id}'.")

    def _save(self) -> None:
        if not self._backup_made:  # één reservekopie per sessie, van vóór de eerste wijziging
            shutil.copyfile(self._path, self._path.with_suffix(".json.bak"))
            self._backup_made = True
        text = json.dumps(self._data, ensure_ascii=False, indent=2) + "\n"
        self._path.write_text(text, encoding="utf-8")
