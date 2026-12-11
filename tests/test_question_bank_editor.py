"""Tests voor het beheer van de vragenbank (werkt op een kopie in tmp_path)."""

import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from importing import QuestionImportError
from service.question_bank_editor import QuestionBankEditor

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def bank(tmp_path, toolbox) -> QuestionBankEditor:
    """Een eigen testbank in tmp_path: een kopie van de vragen ZONDER statussen.

    Zo hangen de tests niet af van wat je in beheer.py al goedkeurde, en blijft
    je echte data/questions.json onaangeroerd (er wordt enkel uit gelezen).
    """
    data = json.loads((ROOT / "data" / "questions.json").read_text(encoding="utf-8"))
    for record in data["questions"]:
        record.pop("status", None)
    path = tmp_path / "questions.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return QuestionBankEditor(path, toolbox)


def saved(bank: QuestionBankEditor) -> dict:
    return json.loads(bank._path.read_text(encoding="utf-8"))


def test_new_questions_start_as_to_check(bank):
    first = bank.ids()[0]
    assert bank.status(first) == "te controleren"


def test_approve_is_saved_with_backup(bank):
    first = bank.ids()[0]
    bank.approve(first)
    assert saved(bank)["questions"][0]["status"] == "goedgekeurd"
    assert bank._path.with_suffix(".json.bak").exists()


def test_check_reports_each_answer_step(bank):
    checks = bank.check(bank.get("bep-cos-4x"))
    assert [c.correct for c in checks] == [True]


def test_check_finds_a_wrong_answer(bank):
    record = bank.get("bep-cos-4x")
    record["steps"][-1]["expected"] = r"\frac{1}{2}"
    assert [c.correct for c in bank.check(record)] == [False]


def test_update_keeps_status_and_validates(bank):
    qid = "bep-cos-4x"
    bank.approve(qid)
    record = bank.get(qid)
    record["difficulty"] = 3
    bank.update(qid, record)
    assert bank.get(qid)["difficulty"] == 3
    assert bank.status(qid) == "goedgekeurd"

    record["difficulty"] = 9  # ongeldig niveau: niets opslaan
    with pytest.raises(QuestionImportError):
        bank.update(qid, record)
    assert bank.get(qid)["difficulty"] == 3


def test_update_refuses_existing_id(bank):
    first, second = bank.ids()[:2]
    record = bank.get(first)
    record["id"] = second
    with pytest.raises(QuestionImportError):
        bank.update(first, record)


def test_delete(bank):
    count = len(bank.ids())
    bank.delete("bep-cos-4x")
    assert len(saved(bank)["questions"]) == count - 1
    with pytest.raises(KeyError):
        bank.get("bep-cos-4x")


def test_beheer_page_opens_without_errors():
    at = AppTest.from_file(str(ROOT / "beheer.py"), default_timeout=60).run()
    assert not at.exception
    assert at.title[0].value == "Beheer vragenbank"
