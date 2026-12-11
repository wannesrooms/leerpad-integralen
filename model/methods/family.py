"""Een familie van methoden: een samengestelde knoop in de methodenboom."""

from __future__ import annotations

from collections.abc import Iterator

from model.methods.method import Method
from model.methods.node import MethodNode


class MethodFamily(MethodNode):
    """Groep methoden, bv. 'Rationale functies'. Kan ook andere families bevatten.

    Compositie: de kinderen horen bij deze familie en bestaan niet los ervan.
    """

    def __init__(self, method_id: str, name: str, aliases: tuple[str, ...] = ()) -> None:
        super().__init__(method_id, name, aliases)
        self._children: list[MethodNode] = []

    def add(self, node: MethodNode) -> None:
        """Voegt een methode of subfamilie toe."""
        if node is self or node.contains(self.id):
            raise ValueError(f"'{node.id}' toevoegen aan '{self.id}' zou een lus maken.")
        if any(child.id == node.id for child in self._children):
            raise ValueError(f"'{self.id}' bevat al een knoop met id '{node.id}'.")
        self._children.append(node)

    def children(self) -> tuple[MethodNode, ...]:
        """De rechtstreekse kinderen, als tuple zodat niemand de lijst van buitenaf wijzigt."""
        return tuple(self._children)

    def leaves(self) -> list[Method]:
        result: list[Method] = []
        for child in self._children:
            result.extend(child.leaves())
        return result

    def walk(self) -> Iterator[MethodNode]:
        yield self
        for child in self._children:
            yield from child.walk()
