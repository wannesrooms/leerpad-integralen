"""Stap 10: hulppagina met alle methoden, handleiding voor leraren als pdf."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

from ui.manual import MANUAL_PDF

TIMEOUT = 180
ROOT = Path(__file__).resolve().parent.parent

HELP_SCRIPT = f"""
import sys
sys.path.insert(0, {str(ROOT)!r})
from ui.pages import help_page
help_page()
"""


def test_method_examples_come_from_the_bank(service):
    examples = service.method_examples("partiele-integratie")
    assert examples, "partiële integratie heeft goedgekeurde voorbeelden"
    assert all(integral and primitive for integral, primitive in examples)
    assert len(examples) <= 2


def test_help_page_lists_the_methods():
    at = AppTest.from_string(HELP_SCRIPT, default_timeout=TIMEOUT).run()
    assert not at.exception
    text = " ".join(str(m.value) for m in at.markdown)
    assert "Partiële integratie" in text or "partiële integratie" in text.lower()
    assert len(at.expander) >= 4


def test_help_page_search_filters_methods():
    at = AppTest.from_string(HELP_SCRIPT, default_timeout=TIMEOUT).run()
    at.text_input[0].set_value("partieelbreuk").run()
    assert not at.exception
    text = " ".join(str(m.value) for m in at.markdown).lower()
    assert "partieelbreuk" in text


def test_manual_pdf_is_shipped():
    assert MANUAL_PDF.exists()
    assert MANUAL_PDF.read_bytes()[:4] == b"%PDF"
