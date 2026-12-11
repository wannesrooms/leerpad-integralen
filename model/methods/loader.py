"""Bouwt een MethodCatalog uit JSON. Apart van de catalogus zelf (single responsibility)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from model.methods.catalog import MethodCatalog
from model.methods.family import MethodFamily
from model.methods.method import Method
from model.methods.node import MethodNode


def _build_node(data: dict[str, Any]) -> MethodNode:
    """Een knoop met 'children' wordt een familie, anders een methode."""
    aliases = tuple(data.get("aliases", ()))
    if "children" in data:
        family = MethodFamily(data["id"], data["name"], aliases)
        for child in data["children"]:
            family.add(_build_node(child))
        return family
    return Method(
        data["id"],
        data["name"],
        aliases,
        when_to_use=data.get("when_to_use", ""),
        example_latex=data.get("example_latex", ""),
        related=tuple(data.get("related", ())),
    )


def catalog_from_dict(data: dict[str, Any]) -> MethodCatalog:
    root = _build_node(data)
    if not isinstance(root, MethodFamily):
        raise ValueError("De wortel van de catalogus moet een familie zijn (met 'children').")
    return MethodCatalog(root)


def load_catalog(path: str | Path) -> MethodCatalog:
    with open(path, encoding="utf-8") as f:
        return catalog_from_dict(json.load(f))
