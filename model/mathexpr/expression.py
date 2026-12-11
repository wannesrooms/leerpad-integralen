"""De interface die de rest van het model gebruikt. Hier staat nergens 'sympy'."""

from __future__ import annotations

from abc import ABC, abstractmethod


class ExpressionError(ValueError):
    """Een tekst kon niet als wiskundige uitdrukking gelezen worden."""


class MathExpression(ABC):
    """Een wiskundige uitdrukking, bv. een integrand of een primitieve.

    Interface-klasse: alleen abstracte methoden (zoals een klasse met enkel
    pure virtual functies in C++).
    """

    @abstractmethod
    def latex(self) -> str:
        """LaTeX-code om de uitdrukking te tonen."""

    @abstractmethod
    def equivalent(self, other: MathExpression, up_to_constant: bool = False) -> bool:
        """Zijn beide uitdrukkingen wiskundig gelijk?

        Met up_to_constant=True mogen ze een constante verschillen,
        zoals twee primitieven van dezelfde functie.
        """

    @abstractmethod
    def parse(self, text: str) -> MathExpression:
        """Leest een nieuwe uitdrukking van hetzelfde soort in (bv. het antwoord van een leerling).

        Gooit ExpressionError als de tekst niet te lezen is.
        """
