from datetime import datetime, timedelta
import numpy as np
import requests
from scipy.stats import norm

TOURS_TENIS = {
    "ATP (Masculino)": "atp",
    "WTA (Femenino)": "wta",
}


def obtener_datos_tenis(tour="atp", dias_atras=21):
    """Descarga partidos recientes y próximos del circuito ATP o WTA desde ESPN."""
    hoy = datetime.now()
    url_scoreboard = f"https://site.api.espn.com/apis/site/v2/sports/tennis/{tour}/scoreboard"
    sesion = requests.Session()

    partidos_terminados = {}
    proximos_partidos = {}

    # 1. Buscar resultados recientes (últimas 3 semanas)
    for d in range(1, dias_atras + 1):
        fecha_str = (hoy - timedelta(days=d)).strftime("%Y%m%d")
        try:
            resp = sesion.get(url_scoreboard, params={"dates": fecha_str}, timeout=8)
            if resp.status_code == 200:
                for ev in resp.json().get("events", []):
                    for comp in ev.get("competitions", []):
                        estado = comp.get("status", {}).get("type", {})
                        if estado.get("completed", False):
                            partidos_terminados[comp["id"]] = comp
        except Exception:
            continue

    # 2. Buscar partidos programados hoy y mañana
    for d in range(0, 2):
        fecha_str = (hoy + timedelta(days=d)).strftime("%Y%m%d")
        try:
            resp = sesion.get(url_scoreboard, params={"dates": fecha_str}, timeout=8)
            if resp.status_code == 200:
                for ev in resp.json().get("events", []):
                    for comp in ev.get("competitions", []):
                        estado = comp.get("status", {}).get("type", {})
                        if estado.get("state") == "pre":
                            proximos_partidos[comp["id"]] = comp
        except Exception:
            continue

    stats_jugadores = {}

    def registrar_jugador(nombre):
        if nombre not in stats_jugadores:
            stats_jugadores[nombre] = {
                "pj": 0,
                "ganados": 0,
                "sets_favor": 0,
                "sets_contra": 0,
                "games_favor": [],
                "games_contra": [],
            }

    for comp in partidos_terminados.values():
        try:
            competidores = comp.get("competitors", [])
            if len(competidores) != 2:
                continue

            j1, j2 = competidores[0], competidores[1]
            n1 = j1["athlete"]["displayName"]
            n2 = j2["athlete"]["displayName"]

            # Extraer games por set (linescores)
            ls1 = [int(s.get("value", 0)) for s in j1.get("linescores", [])]
            ls2 = [int(s.get("value", 0)) for s in j2.get("linescores", [])]

            if not ls1 or not ls2:
                continue

            sets1 = sum(1 for a, b in zip(ls1, ls2) if a > b)
            sets2 = sum(1 for a, b in zip(ls1, ls2) if b > a)
            games1 = sum(ls1)
            games2 = sum(ls2)

            registrar_jugador(n1)
            registrar_jugador(n2)

            stats_jugadores[n1]["pj"] += 1
            stats_jugadores[n2]["pj"] += 1
            if j1.get("winner", False):
                stats_jugadores[n1]["ganados"] += 1
            else:
                stats_jugadores[n2]["ganados"] += 1

            stats_jugadores[n1]["sets_favor"] += sets1
            stats_jugadores[n1]["sets_contra"] += sets2
            stats_jugadores[n1]["games_favor"].append(games1)
            stats_jugadores[n1]["games_contra"].append(games2)

            stats_jugadores[n2]["sets_favor"] += sets2
            stats_jugadores[n2]["sets_contra"] += sets1
            stats_jugadores[n2]["games_favor"].append(games2)
            stats_jugadores[n2]["games_contra"].append(games1)
        except Exception:
            continue

    # Calcular indicadores suavizados por tenista
    resumen_jugadores = {}
    for nombre, d in stats_jugadores.items():
        if d["pj"] > 0:
            # Suavizado para evitar 0% o 100% con 1 solo partido
            win_rate = (d["ganados"] + 0.5) / (d["pj"] + 1.0)
            prom_games_favor = np.mean(d["games_favor"])
            prom_games_contra = np.mean(d["games_contra"])
            resumen_jugadores[nombre] = {
                "pj": d["pj"],
                "win_rate": win_rate,
                "games_favor": prom_games_favor,
                "games_contra": prom_games_contra,
                "total_games_prom": prom_games_favor + prom_games_contra,
            }

    jugadores = sorted(list(resumen_jugadores.keys()))

    # Agenda próxima
    agenda = []
    for comp in proximos_partidos.values():
        try:
            competidores = comp.get("competitors", [])
            if len(competidores) == 2:
                n1 = competidores[0]["athlete"]["displayName"]
                n2 = competidores[1]["athlete"]["displayName"]
                fecha_ev = comp.get("date", "")[:10]
                if n1 in resumen_jugadores and n2 in resumen_jugadores:
                    agenda.append((fecha_ev, n1, n2))
        except Exception:
            continue

    return jugadores, resumen_jugadores, sorted(agenda)


def calcular_pronostico_tenis(j1, j2, stats1, stats2):
    """Calcula probabilidades de victoria y líneas de games en Tenis."""
    # Fuerza relativa combinando tasa de victorias recientes y diferencial de games
    fuerza1 = (stats1["win_rate"] * 0.65) + (
        (stats1["games_favor"] / max(stats1["games_favor"] + stats1["games_contra"], 1)) * 0.35
    )
    fuerza2 = (stats2["win_rate"] * 0.65) + (
        (stats2["games_favor"] / max(stats2["games_favor"] + stats2["games_contra"], 1)) * 0.35
    )

    prob_j1 = fuerza1 / (fuerza1 + fuerza2)
    prob_j2 = 1.0 - prob_j1

    # Proyección de games totales (en partidos al mejor de 3 sets)
    # Mientras más parejo el partido (prob cercana a 50%), más games se juegan
    factor_paridad = 1 - abs(prob_j1 - prob_j2)  # Va de 0 (paliza) a 1 (muy parejo)
    base_games = (stats1["total_games_prom"] + stats2["total_games_prom"]) / 2
    games_esperados = (base_games * 0.6) + ((19.5 + factor_paridad * 6.5) * 0.4)

    # Probabilidad de que se jueguen 3 sets (depende de qué tan parejos son)
    prob_3_sets = min(max(0.22 + (factor_paridad * 0.36), 0.20), 0.60)
    prob_2_sets = 1.0 - prob_3_sets

    lineas_games = {}
    for linea in [20.5, 21.5, 22.5]:
        p_over = float(1 - norm.cdf(linea, loc=games_esperados, scale=4.2))
        lineas_games[linea] = p_over

    return {
        "prob_j1": prob_j1,
        "prob_j2": prob_j2,
        "games_esperados": games_esperados,
        "prob_2_sets": prob_2_sets,
        "prob_3_sets": prob_3_sets,
        "lineas_games": lineas_games,
    }