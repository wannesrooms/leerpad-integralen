"""Knop om de handleiding voor leraren (pdf) te downloaden.

De pdf staat in docs/handleiding_leraren.pdf en gaat mee met de code naar GitHub.
De bron is docs/handleiding_leraren.tex: pas je die aan, compileer dan opnieuw
(bv. in Overleaf) en vervang de pdf.
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

MANUAL_PDF = Path(__file__).resolve().parent.parent / "docs" / "handleiding_leraren.pdf"


def manual_button(where=st, key: str = "handleiding") -> None:
    """Toont een downloadknop voor de handleiding (of een melding als de pdf ontbreekt)."""
    if not MANUAL_PDF.exists():
        where.caption("De handleiding voor leraren (docs/handleiding_leraren.pdf) ontbreekt nog.")
        return
    where.download_button("📄 Handleiding voor leraren (pdf)", MANUAL_PDF.read_bytes(),
                          file_name="handleiding_leraren.pdf", mime="application/pdf", key=key)
