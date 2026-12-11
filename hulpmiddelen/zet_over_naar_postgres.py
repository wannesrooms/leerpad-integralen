"""Zet je lokale quizzen en eigen vragen (en eventueel resultaten) over naar de online databank.

Dit is NIET nodig na elke wijziging. Vragen in data/questions.json gaan gewoon mee met
een push naar GitHub. Dit script is enkel voor wat in je lokale databank staat:
- quizzen die je lokaal in het lerarenscherm klaarzette (data/resultaten.sqlite)
- eigen vragen van leraren (data/eigen_vragen.json)
- met --met-resultaten: ook de pogingen van leerlingen (meestal testdata, dus standaard niet)

Gebruik (Terminal van PyCharm, in de hoofdmap van het project). De URL vind je in je
.streamlit/secrets.toml of op neon.tech (Connect). Zet hem tussen aanhalingstekens:
    python hulpmiddelen/zet_over_naar_postgres.py "postgresql://..."
    python hulpmiddelen/zet_over_naar_postgres.py "postgresql://..." --met-resultaten
Zonder URL leest het script .streamlit/secrets.toml.

Je kan het gerust twee keer uitvoeren: een quiz met dezelfde klascode wordt vervangen,
een eigen vraag die er al is wordt overgeslagen. Resultaten worden wel dubbel toegevoegd,
dus --met-resultaten maar één keer.
"""

from __future__ import annotations

import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # zodat 'storage' en 'model' gevonden worden

from storage import PostgresStorageFactory, SqliteStorageFactory  # noqa: E402

DATA = ROOT / "data"
SECRETS = ROOT / ".streamlit" / "secrets.toml"


def database_url(args: list[str]) -> str:
    urls = [a for a in args if not a.startswith("--")]
    if urls:
        return urls[0]
    if SECRETS.exists():
        url = tomllib.loads(SECRETS.read_text(encoding="utf-8")).get("database", {}).get("url")
        if url:
            return url
    sys.exit("Geef de URL van de databank mee, of zet hem in .streamlit/secrets.toml.")


def main(args: list[str]) -> None:
    with_results = "--met-resultaten" in args
    local = SqliteStorageFactory(DATA)
    print("Verbinden met de online databank...")
    online = PostgresStorageFactory(database_url(args))

    quizzes = local.quizzes().all()
    for quiz in quizzes:
        online.quizzes().save(quiz)
    print(f"Quizzen: {len(quizzes)} overgezet ({', '.join(q.code for q in quizzes) or 'geen'}).")

    target = online.own_questions()
    known = target.ids()
    added = 0
    for record in local.own_questions().records():
        if record["id"] not in known:
            target.add(record)
            added += 1
    print(f"Eigen vragen: {added} toegevoegd, {len(known)} stonden er al.")

    if with_results:
        source, destination = local.attempts(), online.attempts()
        for code in source.class_codes():
            for student, started in source.students(code).items():
                destination.register_student(code, student, started)
            attempts = source.attempts(code)
            for attempt in attempts:
                destination.save(attempt)
            print(f"Klas {code}: {len(attempts)} pogingen overgezet.")
    print("Klaar.")


if __name__ == "__main__":
    main(sys.argv[1:])
