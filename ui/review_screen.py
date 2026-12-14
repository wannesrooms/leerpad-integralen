"""Het controlescherm: één vraag tegelijk bekijken, nakijken en goedkeuren.

Gebruikt door beheer.py (de vragenbank) én door het lerarenscherm (eigen vragen van
leraren, enkel de beheerder). Het scherm kent enkel de interface ReviewSource, dus
het ziet er overal hetzelfde uit en werkt overal op dezelfde manier.

Per vraag: de integraal, alle stappen, hints en verwachte antwoorden met een
automatische controle (✓/✗), en de knoppen Goedkeuren, Aan te passen/Afwijzen,
Verwijderen/Archiveren en Aanpassen (JSON).
"""

from __future__ import annotations

import json
from typing import Any

import streamlit as st

from importing import QuestionImportError
from service.review import STATUS_ICON, ReviewSource

ALL = "(alle)"


class ReviewScreen:
    def __init__(self, source: ReviewSource, key: str = "beheer") -> None:
        self._source = source
        self._key = key  # voorvoegsel voor widgetsleutels (twee schermen botsen niet)

    def render(self, filters=None, default_statuses: tuple[str, ...] | None = None) -> None:
        """filters: waar de filters komen (st.sidebar in beheer.py, standaard boven het scherm)."""
        question_id = self._choose(self._filtered_ids(filters or st.container(), default_statuses))
        if question_id is None:
            return
        record = self._source.get(question_id)
        view_col, action_col = st.columns([3, 2])
        with view_col:
            self._show_question(record)
        with action_col:
            self._actions(question_id, record)

    # ---------- filters ----------
    def _icon(self, status: str) -> str:
        return STATUS_ICON.get(status, "•")

    def _filtered_ids(self, place, default_statuses) -> list[str]:
        source, k = self._source, self._key
        ids = source.ids()
        with place:
            if place is st.sidebar:
                st.header("Filters")
            counts = {s: 0 for s in source.statuses()}
            for qid in ids:
                counts[source.status(qid)] = counts.get(source.status(qid), 0) + 1
            st.caption(" · ".join(f"{self._icon(s)} {s}: {n}" for s, n in counts.items()))
            columns = st.columns(4) if place is not st.sidebar else [st.container()] * 4
            statuses = columns[0].multiselect("Status", source.statuses(), key=f"{k}-f-status",
                                              default=list(default_statuses or source.statuses()))
            levels = columns[1].multiselect("Niveau", [1, 2, 3, 4, 5], default=[1, 2, 3, 4, 5],
                                            key=f"{k}-f-level")
            methods = {m.id: m.name for m in source.catalog().methods()}
            method = columns[2].selectbox("Doelmethode", [ALL, *methods], key=f"{k}-f-method",
                                          format_func=lambda m: methods.get(m, m))
            search = columns[3].text_input("Zoek in id of integraal", key=f"{k}-f-search").strip().lower()

        result = []
        for qid in ids:
            record = source.get(qid)
            if source.status(qid) not in statuses or record.get("difficulty") not in levels:
                continue
            if method != ALL and method not in record.get("target_methods", []):
                continue
            if search and search not in qid.lower() and search not in record.get("integral", "").lower():
                continue
            result.append(qid)
        return result

    # ---------- kiezen: vorige / volgende / volgende te controleren ----------
    def _choose(self, ids: list[str]) -> str | None:
        if not ids:
            st.info("Geen vragen voor deze filters.")
            return None
        state, pick = f"{self._key}_id", f"{self._key}-pick"
        todo_status = self._source.statuses()[0]
        current = st.session_state.get(pick)
        if current not in ids:  # eerste keer, of de vraag valt weg door een filter of verwijderen
            todo = [q for q in ids if self._source.status(q) == todo_status]
            current = st.session_state.get(state) if st.session_state.get(state) in ids else \
                (todo or ids)[0]  # liefst meteen een vraag die nog gecontroleerd moet worden
            st.session_state[pick] = current
        position = ids.index(current)

        left, mid, right = st.columns(3)
        if left.button("◀ Vorige", disabled=position == 0, width="stretch", key=f"{self._key}-prev"):
            current = ids[position - 1]
        if mid.button("Volgende ▶", disabled=position == len(ids) - 1, width="stretch",
                      key=f"{self._key}-next"):
            current = ids[position + 1]
        if right.button(f"{self._icon(todo_status)} Volgende {todo_status}", width="stretch",
                        key=f"{self._key}-todo"):
            todo = [q for q in ids[position + 1:] + ids[:position] if self._source.status(q) == todo_status]
            if todo:
                current = todo[0]
            else:
                st.toast("Alles in deze selectie is al bekeken.")
        st.session_state[pick] = current  # de keuzelijst volgt de knoppen (vóór ze getekend wordt)
        current = st.selectbox(f"Vraag ({ids.index(current) + 1} van {len(ids)})", ids, key=pick,
                               format_func=lambda q: f"{self._icon(self._source.status(q))} {q}")
        st.session_state[state] = current
        return current

    # ---------- de vraag tonen, met controle van de antwoorden ----------
    def _show_question(self, record: dict[str, Any]) -> None:
        catalog = self._source.catalog()
        st.latex(record["integral"])
        targets = ", ".join(catalog.get(m).name for m in record.get("target_methods", []) if m in catalog) or "geen"
        st.caption(f"Niveau {record.get('difficulty')} · {record.get('skill')} · doelmethode: {targets} · "
                   f"{self._source.source_text(record)}")

        try:
            checks = {c.step_number: c for c in self._source.check(record)}
        except QuestionImportError as error:
            st.error(f"Deze vraag kan de site niet inlezen: {error}")
            checks = {}

        for number, step in enumerate(record.get("steps", []), start=1):
            with st.container(border=True):
                st.markdown(f"**Stap {number}** ({step['kind']}): {step.get('prompt', '')}")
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

    # ---------- knoppen en de JSON-editor ----------
    def _actions(self, qid: str, record: dict[str, Any]) -> None:
        source, k = self._source, f"{self._key}-{qid}"
        status = source.status(qid)
        st.markdown(f"Status: **{self._icon(status)} {status}**")
        if note := source.note(qid):
            st.caption(f"💬 {note}")
        a, b, c = st.columns(3)
        if a.button("✅ Goedkeuren", width="stretch", key=f"{k}-ok"):
            self._do(lambda: source.approve(qid))
        if source.asks_note:
            with b.popover(source.send_back_label, width="stretch"):
                note = st.text_area("Waarom? (ziet de maker van de vraag)", key=f"{k}-note")
                if st.button(source.send_back_label, type="primary", key=f"{k}-back"):
                    self._do(lambda: source.send_back(qid, note))
        elif b.button(source.send_back_label, width="stretch", key=f"{k}-back"):
            self._do(lambda: source.send_back(qid))
        with c.popover(source.remove_label, width="stretch"):
            st.write(f"Vraag **{qid}** {source.remove_question}")
            if st.button("Ja", type="primary", key=f"{k}-remove"):
                st.session_state.pop(f"{self._key}_id", None)
                self._do(lambda: source.remove(qid))

        with st.expander("Aanpassen (JSON)"):
            editable = {key: v for key, v in record.items() if key not in source.hidden_fields}
            text = st.text_area("Vraag als JSON", json.dumps(editable, ensure_ascii=False, indent=2),
                                height=400, key=f"{k}-json")
            test_col, save_col = st.columns(2)
            try:
                new_record = json.loads(text)
            except json.JSONDecodeError as error:
                st.error(f"Geen geldige JSON: {error}")
                return
            if test_col.button("Controleer zonder opslaan", width="stretch", key=f"{k}-test"):
                try:
                    for check in source.check(new_record):
                        (st.success if check.correct else st.error)(
                            f"Stap {check.step_number}: {'klopt' if check.correct else 'klopt NIET'}")
                except (QuestionImportError, KeyError) as error:
                    st.error(str(error))
            if save_col.button("💾 Opslaan", type="primary", width="stretch", key=f"{k}-save"):
                try:
                    source.update(qid, new_record)
                except (QuestionImportError, KeyError, ValueError, PermissionError) as error:
                    st.error(f"Niet opgeslagen: {error}")
                else:
                    st.session_state[f"{self._key}_id"] = new_record.get("id", qid)
                    st.toast("Opgeslagen.")
                    st.rerun()

    @staticmethod
    def _do(action) -> None:
        try:
            action()
        except (ValueError, KeyError, PermissionError) as error:
            st.error(str(error))
            return
        st.rerun()
