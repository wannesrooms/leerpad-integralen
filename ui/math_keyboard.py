"""Rekenmachine-knoppen onder het invoerveld, zoals het toetsenbord van GeoGebra.

Een klik voegt tekst toe aan het einde van het invoerveld (Streamlit kent de
cursorpositie niet). Daarom sluiten we ontbrekende haakjes zelf: wie op 'sin'
klikt en '2x' typt, krijgt sin(2x) zonder zelf ')' te typen.
"""

from __future__ import annotations

from dataclasses import dataclass

import streamlit as st


@dataclass(frozen=True)
class Key:
    label: str   # wat op de knop staat (Markdown, LaTeX tussen $...$)
    insert: str  # wat er in het invoerveld bijkomt
    help: str = ""
    as_fraction: bool = False  # True: alles wat er al staat wordt de teller


# Elke rij is een groep knoppen; een nieuwe knop = één regel toevoegen.
ROWS: tuple[tuple[Key, ...], ...] = (
    (
        Key("$x$", "x"),
        Key("$\\square^2$", "^2", "kwadraat"),
        Key("$\\square^{n}$", "^(", "macht: typ daarna de exponent"),
        Key("$\\sqrt{\\square}$", "sqrt(", "vierkantswortel"),
        Key("$\\frac{\\square}{\\square}$", "/(", "breuk: wat er al staat wordt de teller, typ dan de noemer",
            as_fraction=True),
        Key("$($", "("),
        Key("$)$", ")"),
        Key("$\\pi$", "pi"),
    ),
    (
        Key("$e^{\\square}$", "e^(", "exponentiële functie"),
        Key("$\\ln$", "ln(", "natuurlijke logaritme"),
        Key("$|\\square|$", "abs(", "absolute waarde"),
        Key("$\\sin$", "sin("),
        Key("$\\cos$", "cos("),
        Key("$\\tan$", "tan("),
        Key("$\\text{Bgsin}$", "bgsin(", "boogsinus (arcsin)"),
        Key("$\\text{Bgtan}$", "bgtan(", "boogtangens (arctan)"),
    ),
)
_TOKENS = sorted({key.insert for row in ROWS for key in row}, key=len, reverse=True)


def as_numerator(text: str) -> str:
    """'x+1' wordt '(x+1)/(' : de leerling typt daarna de noemer."""
    text = close_brackets(text.strip())
    return f"({text})/(" if text else "1/("


def close_brackets(text: str) -> str:
    """Vult ontbrekende sluithaakjes aan: 'sin(2x' wordt 'sin(2x)'."""
    missing = text.count("(") - text.count(")")
    return text + ")" * missing if missing > 0 else text


def backspace(text: str) -> str:
    """Wist het laatste stuk: een hele knop ('sin(') of anders één teken."""
    stripped = text.rstrip()
    for token in _TOKENS:
        if stripped.endswith(token):
            return stripped[: -len(token)]
    return stripped[:-1]


class MathKeyboard:
    def __init__(self, input_key: str) -> None:
        self._key = input_key  # de sleutel van het tekstveld in st.session_state

    def render(self) -> None:
        for number, row in enumerate(ROWS):
            with st.container(horizontal=True, gap="small", key=f"{self._key}-row{number}"):
                for index, key in enumerate(row):
                    st.button(key.label, help=key.help or None, key=f"{self._key}-k{number}-{index}",
                              on_click=self._press, args=(key,))
                if number == len(ROWS) - 1:
                    st.button("⌫", help="laatste stuk wissen", key=f"{self._key}-back",
                              on_click=self._edit, args=(backspace,))
                    st.button("Wis", key=f"{self._key}-clear", type="tertiary",
                              on_click=self._edit, args=(lambda _: "",))

    # Callbacks lopen vóór het script opnieuw tekent: dan mag je de waarde van
    # een widget nog aanpassen via st.session_state.
    def _press(self, key: Key) -> None:
        if key.as_fraction:
            self._edit(as_numerator)
        else:
            self._edit(lambda text: text + key.insert)

    def _edit(self, change) -> None:
        st.session_state[self._key] = change(st.session_state.get(self._key, ""))
