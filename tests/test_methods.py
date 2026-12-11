"""Tests voor de methodencatalogus. Uitvoeren met: pytest"""

from pathlib import Path

import pytest

from model.methods import Method, MethodCatalog, MethodFamily, load_catalog
from model.methods.node import normalize

DATA = Path(__file__).resolve().parent.parent / "data" / "methods.json"


# ---------- kleine boom om de klassen los te testen ----------

@pytest.fixture
def small_catalog() -> MethodCatalog:
    root = MethodFamily("root", "Toolbox")
    gonio = MethodFamily("gonio", "Goniometrisch")
    gonio.add(Method("carnot", "Formules van Carnot", aliases=("graad verlagen",)))
    gonio.add(Method("simpson", "Formules van Simpson"))
    root.add(gonio)
    root.add(Method("pi", "Partiële integratie", aliases=("PI",), related=("carnot",)))
    return MethodCatalog(root)


def test_normalize_removes_accents_and_case():
    assert normalize("  Partiële   Integratie ") == "partiele integratie"


def test_method_is_its_own_leaf():
    m = Method("carnot", "Carnot")
    assert m.leaves() == [m]
    assert m.contains("carnot")


def test_family_collects_leaves_recursively(small_catalog):
    ids = {m.id for m in small_catalog.methods()}
    assert ids == {"carnot", "simpson", "pi"}
    assert small_catalog.get("gonio").contains("simpson")
    assert not small_catalog.get("gonio").contains("pi")


def test_empty_id_is_refused():
    with pytest.raises(ValueError):
        Method("", "Zonder id")


def test_family_refuses_duplicate_child():
    fam = MethodFamily("f", "Familie")
    fam.add(Method("a", "A"))
    with pytest.raises(ValueError):
        fam.add(Method("a", "Nog eens A"))


def test_family_refuses_itself_as_child():
    fam = MethodFamily("f", "Familie")
    with pytest.raises(ValueError):
        fam.add(fam)


def test_catalog_refuses_duplicate_ids_in_tree():
    root = MethodFamily("root", "Toolbox")
    sub = MethodFamily("sub", "Sub")
    sub.add(Method("x", "X"))
    root.add(sub)
    root.add(Method("x", "X elders"))
    with pytest.raises(ValueError):
        MethodCatalog(root)


def test_catalog_refuses_unknown_related():
    root = MethodFamily("root", "Toolbox")
    root.add(Method("a", "A", related=("bestaat-niet",)))
    with pytest.raises(ValueError):
        MethodCatalog(root)


def test_get_unknown_raises_keyerror(small_catalog):
    with pytest.raises(KeyError):
        small_catalog.get("onbekend")


def test_suggest_exact_name_comes_first(small_catalog):
    assert small_catalog.suggest("formules van carnot")[0].id == "carnot"


def test_suggest_finds_alias_and_typo(small_catalog):
    assert small_catalog.suggest("PI")[0].id == "pi"
    assert small_catalog.suggest("carnott")[0].id == "carnot"


def test_suggest_empty_text_gives_nothing(small_catalog):
    assert small_catalog.suggest("   ") == []


def test_suggest_never_returns_root(small_catalog):
    assert all(n.id != "root" for n in small_catalog.suggest("toolbox"))


def test_expand_family_to_methods(small_catalog):
    assert small_catalog.expand({"gonio"}) == {"carnot", "simpson"}
    assert small_catalog.expand({"gonio", "pi"}) == {"carnot", "simpson", "pi"}


# ---------- de echte toolbox uit data/methods.json ----------

@pytest.fixture
def toolbox() -> MethodCatalog:
    return load_catalog(DATA)


def test_toolbox_has_four_main_families(toolbox):
    assert [f.id for f in toolbox.families()] == [
        "algemeen", "goniometrisch", "rationaal", "irrationaal",
    ]


def test_every_family_has_methods(toolbox):
    for family in toolbox.families():
        assert family.leaves(), f"{family.id} is leeg"


def test_every_method_explains_when_to_use_it(toolbox):
    for method in toolbox.methods():
        assert method.when_to_use, f"{method.id} heeft geen 'when_to_use'"


def test_expand_rationaal(toolbox):
    assert toolbox.expand({"rationaal"}) == {
        "euclidische-deling", "partieelbreuken", "partieelbreuken-herhaald",
        "partieelbreuken-kwadratisch", "teller-afgeleide-noemer",
    }


def test_family_of(toolbox):
    assert toolbox.family_of("carnot").id == "goniometrisch"
    assert toolbox.family_of("bestaat-niet") is None


def test_suggest_only_returns_methods_not_families(toolbox):
    assert all(n.id not in {"rationaal", "goniometrisch"} for n in toolbox.suggest("rationale functies"))


@pytest.mark.parametrize(
    "typed, expected",
    [
        ("carnot", "carnot"),
        ("partiele integratie", "partiele-integratie"),
        ("breuksplitsing", "partieelbreuken"),
        ("staartdeling", "euclidische-deling"),
        ("simpsn", "simpson"),
        ("substitutie", "substitutie-afgeleide"),
        ("grondformule", "grondformule"),
        ("t = ax + b", "lineaire-substitutie"),
        ("radicand", "t-is-radicand"),
    ],
)
def test_toolbox_suggestions(toolbox, typed, expected):
    assert toolbox.suggest(typed)[0].id == expected


def test_word_start_beats_match_inside_word(toolbox):
    # 'tan' moet eerst bij 't = tan x' komen, niet bij een woord waar 'tan' middenin staat
    first = toolbox.suggest("tan")[0].id
    assert first in {"t-is-tan-x", "tan-cot-formules", "x-is-tan"}
