"""De volledige toolbox: één plek die de methodenboom kent en doorzoekt."""

from __future__ import annotations

from collections.abc import Iterable

from model.methods.family import MethodFamily
from model.methods.method import Method
from model.methods.node import MethodNode


class MethodCatalog:
    """Kent alle methoden en families, en zoekt suggesties bij getypte tekst.

    Invarianten (gecontroleerd in de constructor):
    - elke id komt maar één keer voor in de boom;
    - elke id in Method.related bestaat.
    Er is geen Singleton: de catalogus wordt één keer gebouwd en doorgegeven.
    """

    def __init__(self, root: MethodFamily) -> None:
        self._root = root
        self._index: dict[str, MethodNode] = {}
        for node in root.walk():
            if node.id in self._index:
                raise ValueError(f"Dubbele id in de catalogus: '{node.id}'.")
            self._index[node.id] = node
        for method in root.leaves():
            for related_id in method.related:
                if related_id not in self._index:
                    raise ValueError(
                        f"Methode '{method.id}' verwijst naar onbekende id '{related_id}'."
                    )

    def get(self, node_id: str) -> MethodNode:
        """Geeft de methode of familie met deze id."""
        try:
            return self._index[node_id]
        except KeyError:
            raise KeyError(f"Geen methode of familie met id '{node_id}'.") from None

    def __contains__(self, node_id: str) -> bool:
        return node_id in self._index

    def families(self) -> tuple[MethodNode, ...]:
        """De hoofdfamilies (goniometrisch, rationaal, ...), bv. voor de vinkjes van de leraar."""
        return self._root.children()

    def methods(self) -> list[Method]:
        """Alle concrete methoden."""
        return self._root.leaves()

    def family_of(self, method_id: str) -> MethodNode | None:
        """De hoofdfamilie waartoe een methode behoort, bv. voor een label in de keuzelijst."""
        for family in self.families():
            if family.contains(method_id):
                return family
        return None

    def suggest(self, text: str, k: int = 5, min_score: float = 0.45) -> list[Method]:
        """Beste k methoden voor wat de leerling typte, beste eerst.

        Enkel concrete methoden: een familie (zoals 'Rationale functies') is een type
        integrand dat je herkent, geen methode die je als antwoord kiest.
        """
        scored = [(method.match_score(text), method) for method in self.methods()]
        scored = [(s, m) for s, m in scored if s >= min_score]
        scored.sort(key=lambda pair: (-pair[0], pair[1].name))
        return [method for _, method in scored[:k]]

    def expand(self, node_ids: Iterable[str]) -> set[str]:
        """Zet een mix van familie- en methode-id's om naar alle methode-id's eronder.

        Voorbeeld: {'rationaal'} -> {'euclidische-deling', 'breuk-lineair', ...}
        """
        result: set[str] = set()
        for node_id in node_ids:
            result.update(method.id for method in self.get(node_id).leaves())
        return result
