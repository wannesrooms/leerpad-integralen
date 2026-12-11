"""Speel zelf met een vraag in de terminal, nog zonder Streamlit.

Uitvoeren in PyCharm: rechtsklik op dit bestand > Run 'probeer_stap2'.
(Werkt omdat PyCharm de projectmap aan het zoekpad toevoegt.)
"""

from pathlib import Path

from model.mathexpr import SympyExpression
from model.methods import load_catalog
from model.questions import AcceptedMethod, ExpressionStep, Hint, MethodStep, Question, Response, Skill

ROOT = Path(__file__).resolve().parent.parent
catalog = load_catalog(ROOT / "data" / "methods.json")

question = Question(
    "sin-kwadraat",
    SympyExpression.from_latex(r"\int \sin^2 x \, dx"),
    steps=[
        MethodStep(
            "Welke methode gebruik je?",
            accepted=[AcceptedMethod("carnot", 1.0),
                      AcceptedMethod("dubbele-partiele-integratie", 0.5, "Kan, maar omslachtig.")],
            catalog=catalog,
            hints=[Hint("Is de macht van sin x even of oneven?", 0.2)],
        ),
        ExpressionStep("Geef een primitieve.", SympyExpression.from_latex(r"\frac{x}{2}-\frac{\sin(2x)}{4}")),
    ],
    difficulty=2,
    skill=Skill.FULL_SOLUTION,
    target_methods={"carnot"},
)

print("Integraal:", question.integral.latex())
for number, step in enumerate(question.steps(), start=1):
    print(f"\nStap {number}: {step.prompt_latex}")
    hints_used = 0
    while True:
        answer = input("Antwoord (of 'hint'): ").strip()
        if answer == "hint":
            hint = step.hint(hints_used)
            print("Hint:", hint.text_latex if hint else "geen hints meer")
            hints_used += 1 if hint else 0
            continue
        if isinstance(step, MethodStep):
            print("Suggesties:", [n.name for n in catalog.suggest(answer)])
        result = step.grade(Response(answer, hints_used))
        print(f"{result.verdict.value} (score {result.score:.2f}) {result.feedback}")
        if result.mistake:
            print("Fout geregistreerd:", result.mistake.kind.value)
        break
