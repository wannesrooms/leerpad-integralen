"""Keuze van het aantal vragen, gedeeld door het leerling- en het lerarenscherm."""

from __future__ import annotations

import streamlit as st

ENDLESS = "∞"
CUSTOM = "zelf"
FIXED = (5, 10, 20, 30)
OPTIONS = (*FIXED, CUSTOM, ENDLESS)
MAX_CUSTOM = 500


def _label(option) -> str:
    if option == ENDLESS:
        return "∞ oneindig"
    if option == CUSTOM:
        return "zelf kiezen"
    return str(option)


def length_picker(label: str, key: str, default: int | None = 10, help: str | None = None) -> int | None:
    """Geeft een aantal vragen, of None voor oneindig."""
    if default is None:
        start = ENDLESS
    elif default in FIXED:
        start = default
    else:
        start = CUSTOM
    choice = st.radio(label, OPTIONS, index=OPTIONS.index(start), format_func=_label,
                      horizontal=True, key=key, help=help)
    if choice == ENDLESS:
        return None
    if choice == CUSTOM:
        value = default if isinstance(default, int) and default not in FIXED else 15
        return int(st.number_input("Hoeveel vragen?", min_value=1, max_value=MAX_CUSTOM,
                                   value=value, step=1, key=key + "-zelf"))
    return choice
