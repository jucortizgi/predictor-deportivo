from datetime import datetime, timedelta
import numpy as np
import requests
from scipy.stats import norm


def obtener_datos_nba(dias_atras=25):
    """Descarga los últimos partidos de la NBA y los juegos programados para hoy/mañana."""
    print(f"⏳ Descargando partidos recientes ({dias_atras} días) y cartelera NBA...")

    hoy = datetime.now()
    url_scoreboard = (
        "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard"
    )
    sesion = requests.Session()

    partidos_terminados = {}
    proximos_juegos = {}

    # 1. Buscar resultados recientes
    for d in range(1, dias_atras + 1):
        fecha_str = (hoy - timedelta(days=d)).strftime("%Y%m%d")
        try:
            resp = sesion.get(
                url_scoreboard, params={"dates": fecha_str}, timeout=8
            )
            if resp.status_code == 200:
                for ev in resp.json().get("events", []):
                    estado = ev.get("status", {}).get("type", {})
                    if estado.get("completed", False):
                        partidos_terminados[ev["id"]] = ev
        except Exception:
            continue

    # 2. Buscar juegos de hoy y mañana
    for d in range(0, 2):
        fecha_str = (hoy + timedelta(days=d)).strftime("%Y%m%d")
        try:
            resp = sesion.get(
                url_scoreboard, params={"dates": fecha_str}, timeout=8
            )
            if resp.status_code == 200:
                for ev in resp.json().get("events", []):
                    if ev.get("status", {}).get("type", {}).get("state") == "pre":
                        proximos_juegos[ev["id"]] = ev
        except Exception:
            continue

    lista_terminados = list(partidos_terminados.values())
    if not lista_terminados:
        print("⚠️ No se encontraron partidos recientes de NBA.")
        return None, None, None, []

    print(
        f"✅ Analizando {len(lista_terminados)} partidos jugados recientemente..."
    )

    # Extraer marcadores
    historial = []
    for ev in lista_terminados:
        try:
            comp = ev["competitions"][0]["competitors"]
            loc = next(c for c in comp if c["homeAway"] == "home")
            vis = next(c for c in comp if c["homeAway"] == "away")

            historial.append({
                "local": loc["team"]["displayName"],
                "visita": vis["team"]["displayName"],
                "pts_local": int(loc["score"]),
                "pts_visita": int(vis["score"]),
            })
        except Exception:
            continue

    # Media general de puntos por equipo en la NBA
    media_nba = sum(
        h["pts_local"] + h["pts_visita"] for h in historial
    ) / (2 * len(historial))

    equipos = sorted(
        list(
            set([h["local"] for h in historial] + [h["visita"] for h in historial])
        )
    )
    stats_nba = {}

    for eq in equipos:
        pts_favor, pts_contra = [], []
        for h in historial:
            if h["local"] == eq:
                pts_favor.append(h["pts_local"])
                pts_contra.append(h["pts_visita"])
            elif h["visita"] == eq:
                pts_favor.append(h["pts_visita"])
                pts_contra.append(h["pts_local"])

        stats_nba[eq] = {
            "pj": len(pts_favor),
            "pts_favor": np.mean(pts_favor),
            "pts_contra": np.mean(pts_contra),
            "std_favor": max(np.std(pts_favor), 8.0),  # Desviación típica de anotación
        }

    # Cartelera próxima
    cartelera = []
    for ev in proximos_juegos.values():
        try:
            comp = ev["competitions"][0]["competitors"]
            loc = next(c["team"]["displayName"] for c in comp if c["homeAway"] == "home")
            vis = next(c["team"]["displayName"] for c in comp if c["homeAway"] == "away")
            fecha_ev = ev.get("date", "")[:10]
            if loc in stats_nba and vis in stats_nba:
                cartelera.append((fecha_ev, loc, vis))
        except Exception:
            continue

    return equipos, stats_nba, media_nba, sorted(cartelera)


def analizar_partido_nba(local, visita, stats_local, stats_visita, media_nba):
    """Calcula probabilidades en NBA usando Eficiencia Ofensiva/Defensiva y Distribución Normal."""

    # 1. Eficiencia relativa respecto a la media de la liga + ventaja de localía (+2.5 pts)
    ventaja_local = 2.5
    ataque_l = stats_local["pts_favor"] / media_nba
    defensa_l = stats_local["pts_contra"] / media_nba

    ataque_v = stats_visita["pts_favor"] / media_nba
    defensa_v = stats_visita["pts_contra"] / media_nba

    pts_esperados_local = (ataque_l * defensa_v * media_nba) + (ventaja_local / 2)
    pts_esperados_visita = (ataque_v * defensa_l * media_nba) - (ventaja_local / 2)
    total_esperado = pts_esperados_local + pts_esperados_visita

    # 2. Margen esperado (Spread) y desviación estándar combinada
    diferencia_esperada = pts_esperados_local - pts_esperados_visita
    # En NBA la desviación típica del margen entre dos equipos ronda los 11.5 puntos
    std_margen = 11.5
    # La desviación del total de puntos ronda los 15.5 puntos
    std_total = 15.5

    # Probabilidad de que gane el local (diferencia > 0) usando Campana de Gauss (norm.cdf)
    prob_gana_local = 1 - norm.cdf(0, loc=diferencia_esperada, scale=std_margen)
    prob_gana_visita = 1 - prob_gana_local

    # 3. Mostrar análisis
    print(f"\n{'='*62}")
    print(f"🏀 ANÁLISIS NBA: {local} vs {visita}")
    print(f"{'='*62}")
    print(
        f"Marcador proyectado: {local} [{pts_esperados_local:.1f}] - [{pts_esperados_visita:.1f}] {visita}"
    )
    print(f"Total proyectado:    {total_esperado:.1f} puntos\n")

    print("📊 PROBABILIDADES GANADOR Y HÁNDICAP (SPREAD):")
    print(f"   • Ganador Local ({local}):   {prob_gana_local*100:.1f}%")
    print(f"   • Ganador Visita ({visita}): {prob_gana_visita*100:.1f}%")
    if diferencia_esperada > 0:
        print(f"   • Hándicap justo: {local} -{diferencia_esperada:.1f} pts")
    else:
        print(f"   • Hándicap justo: {visita} -{abs(diferencia_esperada):.1f} pts")

    print("\n🔥 LÍNEAS DE PUNTOS TOTALES (OVER / UNDER):")
    # Evaluamos líneas dinámicas alrededor del total proyectado
    linea_base = round(total_esperado)
    for linea in [linea_base - 5.5, linea_base - 0.5, linea_base + 4.5]:
        prob_over = 1 - norm.cdf(linea, loc=total_esperado, scale=std_total)
        print(
            f"   • Más de {linea:.1f} pts: {prob_over*100:.1f}%  (Menos: {(1-prob_over)*100:.1f}%)"
        )

    print("\n🎯 PUNTOS POR EQUIPO (TEAM TOTALS):")
    for eq, pts_esp in [(local, pts_esperados_local), (visita, pts_esperados_visita)]:
        linea_eq = round(pts_esp) - 0.5
        prob_eq = 1 - norm.cdf(linea_eq, loc=pts_esp, scale=11.0)
        print(f"   • {eq} Más de {linea_eq:.1f} pts: {prob_eq*100:.1f}%")

    print(f"{'='*62}\n")


if __name__ == "__main__":
    print("\n🏀 MOTOR DE PRONÓSTICOS NBA (ESPN EN VIVO) 🏀")
    equipos, stats_nba, media_nba, cartelera = obtener_datos_nba()

    if not equipos:
        exit()

    if cartelera:
        print("\n📅 CARTELERA NBA (HOY Y MAÑANA):")
        for idx, (fecha, loc, vis) in enumerate(cartelera, 1):
            print(f"  {idx:2d}. [{fecha}] {loc} vs {vis}")
        print("   0. Elegir cualquier cruce manual")

        sel = input("\nElige el número del juego (o 0 para manual): ").strip()
        if sel.isdigit() and 1 <= int(sel) <= len(cartelera):
            _, loc, vis = cartelera[int(sel) - 1]
            analizar_partido_nba(loc, vis, stats_nba[loc], stats_nba[vis], media_nba)
            exit()

    print("\n📋 Franquicias NBA disponibles:")
    for idx, eq in enumerate(equipos, 1):
        print(f"  {idx:2d}. {eq} ({stats_nba[eq]['pj']} PJ)")

    try:
        idx_l = int(input("\nNúmero equipo LOCAL: ")) - 1
        idx_v = int(input("Número equipo VISITANTE: ")) - 1
        loc, vis = equipos[idx_l], equipos[idx_v]
        analizar_partido_nba(loc, vis, stats_nba[loc], stats_nba[vis], media_nba)
    except (ValueError, IndexError):
        print("❌ Número inválido.")