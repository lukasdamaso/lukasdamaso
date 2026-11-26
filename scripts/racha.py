"""Genera streak.svg con la racha de contribuciones (incluye privadas si el token lo permite).

Usa GraphQL contributionsCollection, que requiere un token con permiso read:user.
"""
import datetime as dt
import os
import sys

import requests

USUARIO = os.environ.get("USUARIO", "lukasdamaso")
TOKEN = os.environ["STATS_TOKEN"]
CONSULTA = """
query($usuario: String!, $desde: DateTime!, $hasta: DateTime!) {
  user(login: $usuario) {
    contributionsCollection(from: $desde, to: $hasta) {
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
  }
}"""


def dias_con_contribucion(hoy: dt.date) -> dict[dt.date, int]:
    """Cuenta contribuciones por día en los últimos 4 años (límite de GitHub por consulta: 1 año)."""
    dias: dict[dt.date, int] = {}
    for anio in range(4):
        hasta = hoy - dt.timedelta(days=365 * anio)
        desde = hasta - dt.timedelta(days=365)
        r = requests.post(
            "https://api.github.com/graphql",
            json={"query": CONSULTA, "variables": {
                "usuario": USUARIO,
                "desde": f"{desde.isoformat()}T00:00:00Z",
                "hasta": f"{hasta.isoformat()}T23:59:59Z"}},
            headers={"Authorization": f"Bearer {TOKEN}"},
            timeout=30,
        )
        r.raise_for_status()
        data = r.json()
        if "errors" in data:
            sys.exit(f"GitHub respondió error: {data['errors'][0].get('message')}")
        for semana in data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]:
            for d in semana["contributionDays"]:
                dias[dt.date.fromisoformat(d["date"])] = d["contributionCount"]
    return dias


def rachas(dias: dict[dt.date, int], hoy: dt.date) -> tuple[int, int, int]:
    total = sum(dias.values())
    # La racha actual puede empezar hoy o ayer (si hoy aún no hay commits).
    d = hoy if dias.get(hoy, 0) > 0 else hoy - dt.timedelta(days=1)
    actual = 0
    while dias.get(d, 0) > 0:
        actual += 1
        d -= dt.timedelta(days=1)
    # Racha más larga: recorre los días con contribución en orden.
    mejor = corrida = 0
    previo = None
    for fecha in sorted(f for f, n in dias.items() if n > 0):
        corrida = corrida + 1 if previo and fecha - previo == dt.timedelta(days=1) else 1
        mejor = max(mejor, corrida)
        previo = fecha
    return total, actual, mejor


def svg(total: int, actual: int, mejor: int) -> str:
    celdas = [("Contribuciones totales", total), ("Racha actual (días)", actual), ("Racha más larga (días)", mejor)]
    bloques = "".join(
        f'<g transform="translate({60 + i * 280}, 0)"><text x="0" y="58" class="n">{v}</text>'
        f'<text x="0" y="90" class="l">{e}</text></g>'
        for i, (e, v) in enumerate(celdas))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="860" height="140" viewBox="0 0 860 140">
  <style>.n{{font:700 40px sans-serif;fill:#fb6e8b}} .l{{font:400 16px sans-serif;fill:#e4e2e2}}</style>
  <rect width="860" height="140" rx="10" fill="#141321" stroke="#e4e2e2" stroke-opacity="0.2"/>
  {bloques}
</svg>
"""


if __name__ == "__main__":
    hoy = dt.datetime.now(dt.timezone.utc).date()
    total, actual, mejor = rachas(dias_con_contribucion(hoy), hoy)
    open("streak.svg", "w", encoding="utf-8").write(svg(total, actual, mejor))
    print(f"total={total} actual={actual} mejor={mejor}")
