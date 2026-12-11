"""Gedeelde opmaak: wat extra CSS bovenop het thema uit .streamlit/config.toml.

Streamlit geeft elke st.container(key="...") de CSS-klasse 'st-key-...'.
Daarmee stijlen we enkel onze eigen blokken, zonder Streamlit zelf te breken.
"""

from __future__ import annotations

import streamlit as st

# Kleuren van de kopbalk en de badges (zelfde familie als primaryColor in .streamlit/config.toml).
HERO_FROM, HERO_MID, HERO_TO = "#0F766E", "#0E7490", "#2563EB"   # petrol -> blauw
ACCENT = "#0F766E"
ACCENT_SOFT = "#E1F0EC"
CARD_BORDER = "#DCE7E4"

_CSS = """
<style>
.block-container { padding-top: 2rem; }
.leerpad-hero {
    background: linear-gradient(120deg, HERO_FROM 0%, HERO_MID 55%, HERO_TO 100%);
    color: white; border-radius: 1.1rem; padding: 1.3rem 1.6rem; margin-bottom: 1.2rem;
    box-shadow: 0 10px 30px rgba(15, 118, 110, .22);
}
.leerpad-hero h1 { color: white; margin: 0; padding: 0; font-size: 2rem; }
.leerpad-hero p { margin: .3rem 0 0 0; opacity: .9; }
.leerpad-hero .integraal { font-family: serif; font-size: 2.6rem; margin-right: .5rem; }
[class*="st-key-kaart"] {
    background: white; border-radius: 1rem; padding: 1.2rem 1.4rem;
    box-shadow: 0 4px 18px rgba(20, 48, 44, .07); border: 1px solid CARD_BORDER;
}
.st-key-kaart-vraag .katex-display .katex { font-size: 1.9em; }
[class*="-row"] button .katex { font-size: 1.05em; }
.leerpad-badge {
    display: inline-block; padding: .15rem .65rem; border-radius: 999px;
    background: ACCENT_SOFT; color: ACCENT; font-weight: 600; font-size: .85rem; margin-right: .35rem;
}
[class*="st-key-"][class*="-row"] button { min-width: 3.1rem; }
</style>
"""


def apply_theme(max_width: str | None = "920px") -> None:
    """max_width None = de volle breedte (lerarenscherm met een brede tabel)."""
    width = f".block-container {{ max-width: {max_width}; }}" if max_width else ""
    css = (_CSS.replace("HERO_FROM", HERO_FROM).replace("HERO_MID", HERO_MID)
           .replace("HERO_TO", HERO_TO).replace("ACCENT_SOFT", ACCENT_SOFT)
           .replace("ACCENT", ACCENT).replace("CARD_BORDER", CARD_BORDER))
    st.markdown(css.replace("</style>", width + "</style>"), unsafe_allow_html=True)


def hero(title: str, subtitle: str) -> None:
    """Gekleurde kopbalk bovenaan een pagina."""
    st.markdown(
        f'<div class="leerpad-hero"><h1><span class="integraal">∫</span>{title}</h1>'
        f"<p>{subtitle}</p></div>",
        unsafe_allow_html=True,
    )


def badges(*texts: str) -> None:
    st.markdown("".join(f'<span class="leerpad-badge">{t}</span>' for t in texts),
                unsafe_allow_html=True)
