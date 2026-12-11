"""Een concrete oplossingsmethode: een blad in de methodenboom."""

from __future__ import annotations

from model.methods.node import MethodNode


class Method(MethodNode):
    """Eén concrete methode, bv. 'Formules van Carnot' of 'x = √a·sin t'.

    Na constructie verandert een methode niet meer (geen setters), zodat geen
    enkele subklasse een invariant kan breken (principle of closed behavior).
    """

    def __init__(
            self,
            method_id: str,
            name: str,
            aliases: tuple[str, ...] = (),
            when_to_use: str = "",
            example_latex: str = "",
            related: tuple[str, ...] = (),
    ) -> None:
        super().__init__(method_id, name, aliases)
        self._when_to_use = when_to_use
        self._example_latex = example_latex
        self._related = tuple(related)

    @property
    def when_to_use(self) -> str:
        """Wanneer gebruik je deze methode? Dient later ook als hint."""
        return self._when_to_use

    @property
    def example_latex(self) -> str:
        return self._example_latex

    @property
    def related(self) -> tuple[str, ...]:
        """Id's van methoden die vaak samen of daarna nodig zijn (de pijlen op je blad)."""
        return self._related

    def leaves(self) -> list[Method]:
        return [self]
