"""Past een aanvulling toe op data/questions.json zonder je eigen werk te overschrijven.

Gebruik (in de Terminal van PyCharm, in de hoofdmap van het project):
    python hulpmiddelen/pas_aanvulling_toe.py data/aanvulling_deel4.json

SLUIT EERST HET BEHEERSCHERM (beheer.py) of klik er na afloop op
"Opnieuw inlezen van schijf": anders schrijft het bij je volgende klik
de oude versie terug.

Wat het doet:
1. "nieuwe_vragen": voegt elke vraag toe waarvan de id nog NIET bestaat.
   Bestaande vragen (en hun status) blijven onaangeroerd.
2. "hints": voegt hints toe aan een stap van een bestaande vraag, maar enkel
   als die stap nog van hetzelfde soort is (je kan de vraag intussen aangepast
   hebben) en als dezelfde hinttekst er nog niet staat.
3. "integraal_fixes": vervangt de integraal enkel als die nog precies de oude
   tekst heeft.
Statussen ("goedgekeurd", ...) worden nooit gewijzigd. Je kan het script
gerust twee keer uitvoeren: de tweede keer verandert er niets.
Vooraf komt er een reservekopie: data/questions.json.voor-aanvulling.bak
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from typing import Any

DATA = Path(__file__).resolve().parent.parent / "data"


def add_questions(records: list[dict[str, Any]], new: list[dict[str, Any]]) -> int:
    existing = {record["id"] for record in records}
    added = [record for record in new if record["id"] not in existing]
    records.extend(added)
    return len(added)


def add_hints(by_id: dict[str, dict[str, Any]], patches: list[dict[str, Any]]) -> tuple[int, list[str]]:
    added, skipped = 0, []
    for patch in patches:
        record = by_id.get(patch["id"])
        steps = record["steps"] if record else []
        if patch["step"] >= len(steps) or steps[patch["step"]]["kind"] != patch["kind"]:
            skipped.append(patch["id"])  # vraag verwijderd of intussen anders opgebouwd
            continue
        step = steps[patch["step"]]
        present = {hint["text"] for hint in step.get("hints", [])}
        for hint in patch["hints"]:
            if hint["text"] not in present:
                step.setdefault("hints", []).append(hint)
                added += 1
    return added, skipped


def fix_integrals(by_id: dict[str, dict[str, Any]], fixes: list[dict[str, Any]]) -> int:
    fixed = 0
    for fix in fixes:
        record = by_id.get(fix["id"])
        if record and record["integral"] == fix["old"]:
            record["integral"] = fix["new"]
            fixed += 1
    return fixed


def main(patch_file: Path) -> None:
    bank_file = DATA / "questions.json"
    bank = json.loads(bank_file.read_text(encoding="utf-8"))
    patch = json.loads(patch_file.read_text(encoding="utf-8"))
    records = bank["questions"]

    shutil.copyfile(bank_file, bank_file.with_name("questions.json.voor-aanvulling.bak"))
    n_questions = add_questions(records, patch.get("nieuwe_vragen", []))
    by_id = {record["id"]: record for record in records}
    n_hints, skipped = add_hints(by_id, patch.get("hints", []))
    n_fixed = fix_integrals(by_id, patch.get("integraal_fixes", []))
    bank_file.write_text(json.dumps(bank, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"{n_questions} vragen toegevoegd (totaal nu {len(records)}).")
    print(f"{n_hints} hints toegevoegd.")
    if n_fixed:
        print(f"{n_fixed} integraal/integralen rechtgezet.")
    if skipped:
        print("Hints overgeslagen (vraag verwijderd of anders opgebouwd):", ", ".join(skipped))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Gebruik: python hulpmiddelen/pas_aanvulling_toe.py data/aanvulling_deel4.json")
    main(Path(sys.argv[1]))
