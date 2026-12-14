"""Methodencatalogus: de toolbox met oplossingsmethoden als boom (Composite-patroon)."""

from model.methods.node import MethodNode
from model.methods.method import Method
from model.methods.family import MethodFamily
from model.methods.catalog import MethodCatalog
from model.methods.loader import load_catalog, catalog_from_dict
from model.methods.guide import (Comparison, Formula, MethodGuide, MethodGuideBook,
                                 WorkedExample, WorkedStep)

__all__ = [
    "MethodNode",
    "Method",
    "MethodFamily",
    "MethodCatalog",
    "load_catalog",
    "catalog_from_dict",
    "Comparison",
    "Formula",
    "MethodGuide",
    "MethodGuideBook",
    "WorkedExample",
    "WorkedStep",
]
