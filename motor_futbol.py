import numpy as np
from scipy.stats import poisson


def calcular_linea_poisson(
    promedio_local_favor,
    promedio_local_contra,
    promedio_visita_favor,
    promedio_visita_contra,
    media_liga,
    lineas,
):
    ataque_l = promedio_local_favor / media_liga
    defensa_l = promedio_local_contra / media_liga
    ataque_v = promedio_visita_favor / media_liga
    defensa_v = promedio_visita_contra / media_liga

    esperado_local = ataque_l * defensa_v * media_liga
    esperado_visita = ataque_v * defensa_l * media_liga
    esperado_total = esperado_local + esperado_visita

    resultados_lineas = {}
    for linea in lineas:
        prob_over = 1 - poisson.cdf(int(linea), esperado_total)
        resultados_lineas[linea] = prob_over

    return esperado_local, esperado_visita, esperado_total, resultados_lineas


def obtener_analisis_futbol_dict(
    local, visita, stats_local, stats_visita, medias_liga
):
    """Devuelve todos los cálculos estructurados y filtra las mejores sugerencias."""
    gl, gv, g_tot, g_lineas = calcular_linea_poisson(
        stats_local["goles_favor"],
        stats_local["goles_contra"],
        stats_visita["goles_favor"],
        stats_visita["goles_contra"],
        medias_liga["goles"],
        [1.5, 2.5, 3.5],
    )

    p_l = [poisson.pmf(i, gl) for i in range(8)]
    p_v = [poisson.pmf(i, gv) for i in range(8)]
    matriz = np.outer(p_l, p_v)
    prob_1 = float(np.sum(np.tril(matriz, -1)))
    prob_x = float(np.sum(np.diag(matriz)))
    prob_2 = float(np.sum(np.triu(matriz, 1)))
    btts = float(sum(matriz[i, j] for i in range(1, 8) for j in range(1, 8)))

    cl, cv, c_tot, c_lineas = calcular_linea_poisson(
        stats_local["corners_favor"],
        stats_local["corners_contra"],
        stats_visita["corners_favor"],
        stats_visita["corners_contra"],
        medias_liga["corners"],
        [8.5, 9.5, 10.5],
    )

    tl, tv, t_tot, t_lineas = calcular_linea_poisson(
        stats_local["tiros_arco_favor"],
        stats_local["tiros_arco_contra"],
        stats_visita["tiros_arco_favor"],
        stats_visita["tiros_arco_contra"],
        medias_liga["tiros_arco"],
        [7.5, 8.5, 9.5],
    )

    tar_l, tar_v, tar_tot, tar_lineas = calcular_linea_poisson(
        stats_local["tarjetas_favor"],
        stats_local["tarjetas_contra"],
        stats_visita["tarjetas_favor"],
        stats_visita["tarjetas_contra"],
        medias_liga["tarjetas"],
        [3.5, 4.5, 5.5],
    )

    # Recopilar todos los mercados candidatos para destacar los más fuertes
    candidatos = [
        (f"Gana {local} (1)", prob_1),
        (f"Gana {visita} (2)", prob_2),
        (f"Doble Oportunidad {local} o Empate (1X)", prob_1 + prob_x),
        (f"Doble Oportunidad {visita} o Empate (X2)", prob_2 + prob_x),
        ("Ambos equipos anotan (Sí)", btts),
        ("Ambos equipos anotan (No)", 1 - btts),
    ]
    for l, p in g_lineas.items():
        candidatos.append((f"Más de {l} goles", p))
        candidatos.append((f"Menos de {l} goles", 1 - p))
    for l, p in c_lineas.items():
        candidatos.append((f"Más de {l} tiros de esquina", p))
        candidatos.append((f"Menos de {l} tiros de esquina", 1 - p))
    for l, p in t_lineas.items():
        candidatos.append((f"Más de {l} tiros al arco", p))
    for l, p in tar_lineas.items():
        candidatos.append((f"Más de {l} tarjetas", p))
        candidatos.append((f"Menos de {l} tarjetas", 1 - p))

    # Ordenar de mayor a menor probabilidad y tomar los Top 5
    top_picks = sorted(candidatos, key=lambda x: x[1], reverse=True)[:5]

    return {
        "goles": {"local": gl, "visita": gv, "total": g_tot, "1": prob_1, "X": prob_x, "2": prob_2, "btts": btts, "lineas": g_lineas},
        "corners": {"local": cl, "visita": cv, "total": c_tot, "lineas": c_lineas},
        "tiros_arco": {"local": tl, "visita": tv, "total": t_tot, "lineas": t_lineas},
        "tarjetas": {"local": tar_l, "visita": tar_v, "total": tar_tot, "lineas": tar_lineas},
        "top_picks": top_picks,
    }


def analizar_partido_completo(local, visita, stats_local, stats_visita, medias_liga):
    res = obtener_analisis_futbol_dict(local, visita, stats_local, stats_visita, medias_liga)
    print(f"\n{'='*60}\n🏟️  {local} vs {visita}\n{'='*60}")
    print("🔥 TOP 5 SUGERENCIAS:")
    for nombre, prob in res["top_picks"]:
        print(f"   • {nombre}: {prob*100:.1f}%")