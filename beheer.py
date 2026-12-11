"""Beheerscherm voor de vragenbank: enkel voor jezelf, niet voor leerlingen of leraren.

Starten in een tweede Terminal van PyCharm (de site mag ondertussen blijven draaien):
    streamlit run beheer.py --server.port 8502

Per vraag zie je de integraal, alle stappen, hints en verwachte antwoorden,
met een automatische controle (✓/✗). Je kunt de vraag aanpassen (JSON),
goedkeuren, als 'aan te passen' markeren of verwijderen. Elke wijziging
wordt meteen in data/questions.json bewaard; bij de eerste wijziging komt er
een reservekopie data/questions.json.bak.

Let op: de site (app.py) leest de vragen één keer in. Na wijzigingen: in de
site rechtsboven op ⋮ > Clear cache klikken, of de site herstarten.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import streamlit as st

from importing import QuestionImportError
from model.methods import load_catalog
from service.question_bank_editor import STATUSES, QuestionBankEditor

DATA = Path(__file__).resolve().parent / "data"
STATUS_ICON = {"te controleren": "⏳", "goedgekeurd": "✅", "aan te passen": "✏️"}


def editor() -> QuestionBankEditor:
    """Eén editor per browsersessie (houdt de reservekopie bij)."""
    if "beheer_editor" not in st.session_state:
        catalog = load_catalog(DATA / "methods.json")
        st.session_state["beheer_editor"] = QuestionBankEditor(DATA / "questions.json", catalog)
    return st.session_state["beheer_editor"]


def filtered_ids(bank: QuestionBankEditor) -> list[str]:
    """Zijbalk met filters; geeft de id's die overblijven."""
    st.sidebar.header("Filters")
    counts = bank.count_by_status()
    st.sidebar.caption(" · ".join(f"{STATUS_ICON[s]} {s}: {n}" for s, n in counts.items()))
    statuses = st.sidebar.multiselect("Status", STATUSES, default=list(STATUSES))
    levels = st.sidebar.multiselect("Niveau", [1, 2, 3, 4, 5], default=[1, 2, 3, 4, 5])
    methods = {m.id: m.name for m in bank.catalog().methods()}
    method = st.sidebar.selectbox("Doelmethode", ["(alle)", *methods], format_func=lambda m: methods.get(m, m))
    search = st.sidebar.text_input("Zoek in id of integraal").strip().lower()
    if st.sidebar.button("Opnieuw inlezen van schijf"):
        del st.session_state["beheer_editor"]
        st.rerun()

    result = []
    for qid in bank.ids():
        record = bank.get(qid)
        if bank.status(qid) not in statuses or record["difficulty"] not in levels:
            continue
        if method != "(alle)" and method not in record.get("target_methods", []):
            continue
        if search and search not in qid.lower() and search not in record["integral"].lower():
            continue
        result.append(qid)
    return result


def choose(bank: QuestionBankEditor, ids: list[str]) -> str | None:
    """Keuzelijst + knoppen vorige/volgende/volgende te controleren."""
    if not ids:
        st.info("Geen vragen voor deze filters.")
        return None
    current = st.session_state.get("beheer_id")
    if current not in ids:
        current = ids[0]
    position = ids.index(current)

    left, mid, right = st.columns(3)
    if left.button("◀ Vorige", disabled=position == 0, use_container_width=True):
        current = ids[position - 1]
    if mid.button("Volgende ▶", disabled=position == len(ids) - 1, use_container_width=True):
        current = ids[position + 1]
    if right.button("⏳ Volgende te controleren", use_container_width=True):
        todo = [q for q in ids[position + 1:] + ids[:position] if bank.status(q) == "te controleren"]
        if todo:
            current = todo[0]
        else:
            st.toast("Alles in deze selectie is al bekeken.")
    current = st.selectbox(
        f"Vraag ({ids.index(current) + 1} van {len(ids)})", ids, index=ids.index(current),
        format_func=lambda q: f"{STATUS_ICON[bank.status(q)]} {q}",
    )
    st.session_state["beheer_id"] = current
    return current


def show_question(bank: QuestionBankEditor, record: dict[str, Any]) -> None:
    """Toont de vraag zoals ze in de bank staat, met controle van de antwoorden."""
    catalog = bank.catalog()
    st.latex(record["integral"])
    targets = ", ".join(catalog.get(m).name for m in record.get("target_methods", [])) or "geen"
    st.caption(f"Niveau {record['difficulty']} · {record['skill']} · doelmethode: {targets} · "
               f"bron: {record.get('author', '?')}")

    try:
        checks = {c.step_number: c for c in bank.check(record)}
    except QuestionImportError as error:
        st.error(f"Deze vraag kan de site niet inlezen: {error}")
        checks = {}

    for number, step in enumerate(record["steps"], start=1):
        with st.container(border=True):
            st.markdown(f"**Stap {number}** ({step['kind']}): {step['prompt']}")
            if step["kind"] == "multiple_choice":
                for option in step["options"]:
                    mark = "✅" if option["score"] == 1 else ("🟡" if option["score"] > 0 else "❌")
                    feedback = f"  \n  ↳ _{option['feedback']}_" if option.get("feedback") else ""
                    st.markdown(f"- {mark} {option['label']} (score {option['score']}){feedback}")
            elif step["kind"] == "method":
                for accepted in step["accepted"]:
                    name = catalog.get(accepted["method"]).name if accepted["method"] in catalog else accepted["method"]
                    feedback = f"  \n  ↳ _{accepted['feedback']}_" if accepted.get("feedback") else ""
                    st.markdown(f"- **{name}** (kwaliteit {accepted['quality']}){feedback}")
            elif step["kind"] == "expression":
                st.latex(step["expected"])
                check = checks.get(number)
                if check is None:
                    st.warning("Niet gecontroleerd.")
                elif check.correct:
                    st.success("✓ Het verwachte antwoord klopt.")
                else:
                    st.error("✗ Het verwachte antwoord klopt NIET bij deze integraal.")
                if not step.get("up_to_constant", True):
                    st.caption("Exacte waarde: '+ C' telt hier niet.")
            for hint in step.get("hints", []):
                st.markdown(f"💡 Hint (−{hint.get('penalty', 0)}): {hint['text']}")


def actions(bank: QuestionBankEditor, qid: str, record: dict[str, Any]) -> None:
    """Knoppen voor status en verwijderen, en de JSON-editor."""
    st.markdown(f"Status: **{STATUS_ICON[bank.status(qid)]} {bank.status(qid)}**")
    a, b, c = st.columns(3)
    if a.button("✅ Goedkeuren", use_container_width=True):
        bank.approve(qid)
        st.rerun()
    if b.button("✏️ Aan te passen", use_container_width=True):
        bank.set_status(qid, "aan te passen")
        st.rerun()
    with c.popover("🗑 Verwijderen", use_container_width=True):
        st.write(f"Vraag **{qid}** definitief verwijderen?")
        if st.button("Ja, verwijderen", type="primary"):
            bank.delete(qid)
            st.session_state.pop("beheer_id", None)
            st.rerun()

    with st.expander("Aanpassen (JSON)"):
        editable = {k: v for k, v in record.items() if k != "status"}  # status via de knoppen
        text = st.text_area("Vraag als JSON", json.dumps(editable, ensure_ascii=False, indent=2),
                            height=400, key=f"json_{qid}")
        test_col, save_col = st.columns(2)
        try:
            new_record = json.loads(text)
        except json.JSONDecodeError as error:
            st.error(f"Geen geldige JSON: {error}")
            return
        if test_col.button("Controleer zonder opslaan", use_container_width=True):
            try:
                for check in bank.check(new_record):
                    (st.success if check.correct else st.error)(
                        f"Stap {check.step_number}: {'klopt' if check.correct else 'klopt NIET'}")
            except (QuestionImportError, KeyError) as error:
                st.error(str(error))
        if save_col.button("💾 Opslaan", type="primary", use_container_width=True):
            try:
                bank.update(qid, new_record)
            except (QuestionImportError, KeyError) as error:
                st.error(f"Niet opgeslagen: {error}")
            else:
                st.session_state["beheer_id"] = new_record["id"]
                st.toast("Opgeslagen.")
                st.rerun()


st.set_page_config(page_title="Beheer vragenbank", page_icon="🛠", layout="wide")
st.title("Beheer vragenbank")
bank = editor()
question_id = choose(bank, filtered_ids(bank))
if question_id is not None:
    record = bank.get(question_id)
    view_col, action_col = st.columns([3, 2])
    with view_col:
        show_question(bank, record)
    with action_col:
        actions(bank, question_id, record)
