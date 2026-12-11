"""Tests voor hulpmiddelen/pas_aanvulling_toe.py: vult aan zonder je werk te overschrijven."""

import importlib.util
import json
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "hulpmiddelen" / "pas_aanvulling_toe.py"
spec = importlib.util.spec_from_file_location("pas_aanvulling_toe", SCRIPT)
aanvulling = importlib.util.module_from_spec(spec)
spec.loader.exec_module(aanvulling)


def vraag(qid, status=None, hints=None):
    step = {"kind": "expression", "prompt": "Geef een primitieve.", "expected": "x^2"}
    if hints:
        step["hints"] = hints
    record = {"id": qid, "integral": r"\int 2x\,dx", "steps": [step]}
    if status:
        record["status"] = status
    return record


def test_bestaande_vraag_en_status_blijven(tmp_path, monkeypatch):
    data = tmp_path / "data"
    data.mkdir()
    (data / "questions.json").write_text(json.dumps({"questions": [vraag("a", status="goedgekeurd")]}))
    patch = tmp_path / "patch.json"
    patch.write_text(json.dumps({
        "nieuwe_vragen": [vraag("a"), vraag("b")],  # "a" bestaat al: niet overschrijven
        "hints": [{"id": "a", "step": 0, "kind": "expression", "hints": [{"text": "tip", "penalty": 0.2}]},
                  {"id": "a", "step": 0, "kind": "method", "hints": [{"text": "fout soort", "penalty": 0.2}]}],
    }))
    monkeypatch.setattr(aanvulling, "DATA", data)

    aanvulling.main(patch)
    aanvulling.main(patch)  # tweede keer: niets dubbel

    records = json.loads((data / "questions.json").read_text())["questions"]
    assert [r["id"] for r in records] == ["a", "b"]
    assert records[0]["status"] == "goedgekeurd"
    assert records[0]["steps"][0]["hints"] == [{"text": "tip", "penalty": 0.2}]
    assert (data / "questions.json.voor-aanvulling.bak").exists()
