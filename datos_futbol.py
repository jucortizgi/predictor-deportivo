from datetime import datetime, timedelta
from motor_futbol import analizar_partido_completo
import requests

LIGAS_ESPN = {
    "1": ("Premier League (Inglaterra)", "eng.1"),
    "2": ("La Liga (España)", "esp.1"),
    "3": ("Serie A (Italia)", "ita.1"),
    "4": ("Bundesliga (Alemania)", "ger.1"),
    "5": ("Ligue 1 (Francia)", "fra.1"),
    "6": ("UEFA Champions League", "uefa.champions"),
}


def obtener_datos_espn(codigo_liga, dias_atras=50):
    """Consulta los últimos partidos jugados y diferencia rendimiento de LOCAL vs VISITA."""
    hoy = datetime.now()
    url_scoreboard = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{codigo_liga}/scoreboard"

    sesion = requests.Session()
    eventos_terminados = {}
    proximos_partidos = {}

    # 1. Buscar partidos jugados (hacia atrás)
    for d in range(0, dias_atras + 1):
        fecha_str = (hoy - timedelta(days=d)).strftime("%Y%m%d")
        try:
            resp = sesion.get(
                url_scoreboard, params={"dates": fecha_str}, timeout=8
            )
            if resp.status_code == 200:
                for ev in resp.json().get("events", []):
                    estado = ev.get("status", {}).get("type", {})
                    if estado.get("completed", False):
                        eventos_terminados[ev["id"]] = ev
                    elif estado.get("state") == "pre":
                        proximos_partidos[ev["id"]] = ev
        except Exception:
            continue

    # 2. Buscar partidos programados (próximos 4 días)
    for d in range(1, 5):
        fecha_str = (hoy + timedelta(days=d)).strftime("%Y%m%d")
        try:
            resp = sesion.get(
                url_scoreboard, params={"dates": fecha_str}, timeout=8
            )
            if resp.status_code == 200:
                for ev in resp.json().get("events", []):
                    if (
                        ev.get("status", {}).get("type", {}).get("state")
                        == "pre"
                    ):
                        proximos_partidos[ev["id"]] = ev
        except Exception:
            continue

    lista_terminados = list(eventos_terminados.values())
    if not lista_terminados:
        return None, None, None, []

    registros = []
    for ev in lista_terminados:
        event_id = ev["id"]
        url_summary = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{codigo_liga}/summary"
        try:
            r_sum = sesion.get(
                url_summary, params={"event": event_id}, timeout=8
            )
            data_sum = r_sum.json()

            comp = data_sum["header"]["competitions"][0]["competitors"]
            local_info = next(c for c in comp if c["homeAway"] == "home")
            visita_info = next(c for c in comp if c["homeAway"] == "away")

            nombre_local = local_info["team"]["displayName"]
            nombre_visita = visita_info["team"]["displayName"]
            goles_local = int(local_info.get("score", 0))
            goles_visita = int(visita_info.get("score", 0))

            equipos_box = data_sum.get("boxscore", {}).get("teams", [])
            if len(equipos_box) < 2:
                continue

            def extraer_stat(equipo_box, stat_name, default=0.0):
                for s in equipo_box.get("statistics", []):
                    if s.get("name") == stat_name:
                        try:
                            return float(s.get("displayValue", default))
                        except ValueError:
                            return default
                return default

            box_local = next(
                b
                for b in equipos_box
                if b["team"]["displayName"] == nombre_local
            )
            box_visita = next(
                b
                for b in equipos_box
                if b["team"]["displayName"] == nombre_visita
            )

            registros.append({
                "local": nombre_local,
                "visita": nombre_visita,
                "gl": goles_local,
                "gv": goles_visita,
                "cl": extraer_stat(box_local, "wonCorners", 5.0),
                "cv": extraer_stat(box_visita, "wonCorners", 5.0),
                "tl": extraer_stat(box_local, "shotsOnTarget", 4.0),
                "tv": extraer_stat(box_visita, "shotsOnTarget", 4.0),
                "tar_l": extraer_stat(box_local, "yellowCards", 2.0),
                "tar_v": extraer_stat(box_visita, "yellowCards", 2.0),
            })
        except Exception:
            continue

    if not registros:
        return None, None, None, []

    n = len(registros)
    medias_liga = {
        "goles": max(sum(r["gl"] + r["gv"] for r in registros) / (2 * n), 0.5),
        "goles_local": max(sum(r["gl"] for r in registros) / n, 0.5),
        "goles_visita": max(sum(r["gv"] for r in registros) / n, 0.5),
        "corners": max(
            sum(r["cl"] + r["cv"] for r in registros) / (2 * n), 1.0
        ),
        "tiros_arco": max(
            sum(r["tl"] + r["tv"] for r in registros) / (2 * n), 1.0
        ),
        "tarjetas": max(
            sum(r["tar_l"] + r["tar_v"] for r in registros) / (2 * n), 0.5
        ),
    }

    equipos = sorted(
        list(
            set(
                [r["local"] for r in registros]
                + [r["visita"] for r in registros]
            )
        )
    )
    stats_equipos = {}
    peso_liga = 1.5

    for eq in equipos:
        loc_gf, loc_gc, loc_cf, loc_cc, loc_tf, loc_tc, loc_tarf, loc_tarc = (
            [],
            [],
            [],
            [],
            [],
            [],
            [],
            [],
        )
        vis_gf, vis_gc, vis_cf, vis_cc, vis_tf, vis_tc, vis_tarf, vis_tarc = (
            [],
            [],
            [],
            [],
            [],
            [],
            [],
            [],
        )

        for r in registros:
            if r["local"] == eq:
                loc_gf.append(r["gl"])
                loc_gc.append(r["gv"])
                loc_cf.append(r["cl"])
                loc_cc.append(r["cv"])
                loc_tf.append(r["tl"])
                loc_tc.append(r["tv"])
                loc_tarf.append(r["tar_l"])
                loc_tarc.append(r["tar_v"])
            elif r["visita"] == eq:
                vis_gf.append(r["gv"])
                vis_gc.append(r["gl"])
                vis_cf.append(r["cv"])
                vis_cc.append(r["cl"])
                vis_tf.append(r["tv"])
                vis_tc.append(r["tl"])
                vis_tarf.append(r["tar_v"])
                vis_tarc.append(r["tar_l"])

        pj_loc = len(loc_gf)
        pj_vis = len(vis_gf)

        stats_equipos[eq] = {
            "pj": pj_loc + pj_vis,
            "local": {
                "goles_favor": (
                    sum(loc_gf) + peso_liga * medias_liga["goles_local"]
                ) / (pj_loc + peso_liga),
                "goles_contra": (
                    sum(loc_gc) + peso_liga * medias_liga["goles_visita"]
                ) / (pj_loc + peso_liga),
                "corners_favor": (
                    sum(loc_cf) + peso_liga * medias_liga["corners"]
                ) / (pj_loc + peso_liga),
                "corners_contra": (
                    sum(loc_cc) + peso_liga * medias_liga["corners"]
                ) / (pj_loc + peso_liga),
                "tiros_arco_favor": (
                    sum(loc_tf) + peso_liga * medias_liga["tiros_arco"]
                ) / (pj_loc + peso_liga),
                "tiros_arco_contra": (
                    sum(loc_tc) + peso_liga * medias_liga["tiros_arco"]
                ) / (pj_loc + peso_liga),
                "tarjetas_favor": (
                    sum(loc_tarf) + peso_liga * medias_liga["tarjetas"]
                ) / (pj_loc + peso_liga),
                "tarjetas_contra": (
                    sum(loc_tarc) + peso_liga * medias_liga["tarjetas"]
                ) / (pj_loc + peso_liga),
            },
            "visita": {
                "goles_favor": (
                    sum(vis_gf) + peso_liga * medias_liga["goles_visita"]
                ) / (pj_vis + peso_liga),
                "goles_contra": (
                    sum(vis_gc) + peso_liga * medias_liga["goles_local"]
                ) / (pj_vis + peso_liga),
                "corners_favor": (
                    sum(vis_cf) + peso_liga * medias_liga["corners"]
                ) / (pj_vis + peso_liga),
                "corners_contra": (
                    sum(vis_cc) + peso_liga * medias_liga["corners"]
                ) / (pj_vis + peso_liga),
                "tiros_arco_favor": (
                    sum(vis_tf) + peso_liga * medias_liga["tiros_arco"]
                ) / (pj_vis + peso_liga),
                "tiros_arco_contra": (
                    sum(vis_tc) + peso_liga * medias_liga["tiros_arco"]
                ) / (pj_vis + peso_liga),
                "tarjetas_favor": (
                    sum(vis_tarf) + peso_liga * medias_liga["tarjetas"]
                ) / (pj_vis + peso_liga),
                "tarjetas_contra": (
                    sum(vis_tarc) + peso_liga * medias_liga["tarjetas"]
                ) / (pj_vis + peso_liga),
            },
        }

    agenda = []
    for ev in proximos_partidos.values():
        try:
            comp = ev["competitions"][0]["competitors"]
            loc = next(
                c["team"]["displayName"]
                for c in comp
                if c["homeAway"] == "home"
            )
            vis = next(
                c["team"]["displayName"]
                for c in comp
                if c["homeAway"] == "away"
            )
            fecha_ev = ev.get("date", "")[:10]
            if loc in stats_equipos and vis in stats_equipos:
                agenda.append((fecha_ev, loc, vis))
        except Exception:
            continue

    return equipos, stats_equipos, medias_liga, sorted(agenda)


if __name__ == "__main__":
    print("\n🏆 MOTOR DE PRONÓSTICOS DE FÚTBOL (ESPN EN VIVO) 🏆")
    for clave, (nombre, _) in LIGAS_ESPN.items():
        print(f"  {clave}. {nombre}")

    opcion = input("\nElige el número de la liga: ").strip()
    if opcion not in LIGAS_ESPN:
        print("❌ Opción no válida.")
        exit()

    nombre_liga, codigo_liga = LIGAS_ESPN[opcion]
    equipos, stats_equipos, medias_liga, agenda = obtener_datos_espn(
        codigo_liga
    )

    if not equipos:
        exit()

    print(f"\n📋 Equipos disponibles en {nombre_liga}:")
    for idx, eq in enumerate(equipos, 1):
        print(f"  {idx:2d}. {eq} ({stats_equipos[eq]['pj']} PJ)")

    try:
        idx_local = int(input("\nNúmero del equipo LOCAL: ")) - 1
        idx_visita = int(input("Número del equipo VISITANTE: ")) - 1

        equipo_local = equipos[idx_local]
        equipo_visita = equipos[idx_visita]

        analizar_partido_completo(
            local=equipo_local,
            visita=equipo_visita,
            stats_local=stats_equipos[equipo_local]["local"],
            stats_visita=stats_equipos[equipo_visita]["visita"],
            medias_liga=medias_liga,
        )
    except (ValueError, IndexError):
        print("❌ Número de equipo inválido.")