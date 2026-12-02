from datetime import datetime
import os
from datos_futbol import LIGAS_ESPN, obtener_datos_espn
from datos_nba import obtener_datos_nba
from datos_tenis import TOURS_TENIS, calcular_pronostico_tenis, obtener_datos_tenis
from motor_futbol import obtener_analisis_futbol_dict
import pandas as pd
from scipy.stats import norm
import streamlit as st

st.set_page_config(
    page_title="Predictor Deportivo Pro",
    page_icon="📊",
    layout="wide",
)

ARCHIVO_HISTORIAL = "historial_pronosticos.csv"


def guardar_en_historial(deporte, partido, pronostico, probabilidad):
    """Guarda un pronóstico seleccionado en el CSV local."""
    nuevo = pd.DataFrame([{
        "Fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "Deporte": deporte,
        "Partido": partido,
        "Pronóstico": pronostico,
        "Probabilidad": f"{probabilidad*100:.1f}%",
        "Acertado": False,
    }])
    if os.path.exists(ARCHIVO_HISTORIAL):
        df_actual = pd.read_csv(ARCHIVO_HISTORIAL)
        df_final = pd.concat([nuevo, df_actual], ignore_index=True)
    else:
        df_final = nuevo
    df_final.to_csv(ARCHIVO_HISTORIAL, index=False)


st.title("📊 Motor de Pronósticos Deportivos (Fútbol, NBA & Tenis)")
st.caption("Modelos estadísticos en tiempo real + Seguimiento de efectividad")


@st.cache_data(ttl=1800, show_spinner="Descargando estadísticas recientes de Fútbol...")
def cargar_futbol(codigo_liga):
    return obtener_datos_espn(codigo_liga)


@st.cache_data(ttl=1800, show_spinner="Descargando estadísticas recientes de NBA...")
def cargar_nba():
    return obtener_datos_nba()


@st.cache_data(ttl=1800, show_spinner="Descargando estadísticas recientes de Tenis...")
def cargar_tenis(tour):
    return obtener_datos_tenis(tour)


menu = st.sidebar.radio(
    "Navegación",
    ["⚽ Fútbol", "🏀 NBA", "🎾 Tenis", "📝 Historial de Aciertos"],
)

# =====================================================================
# 1. SECCIÓN FÚTBOL
# =====================================================================
if menu == "⚽ Fútbol":
    nombres_ligas = {v[0]: v[1] for v in LIGAS_ESPN.values()}
    liga_sel = st.sidebar.selectbox("Liga / Competición", list(nombres_ligas.keys()))
    codigo_liga = nombres_ligas[liga_sel]

    equipos, stats_equipos, medias_liga, agenda = cargar_futbol(codigo_liga)

    if not equipos:
        st.warning("No se encontraron partidos recientes para esta competición.")
        st.stop()

    modo = st.radio(
        "Modo de selección",
        ["📅 Próximos partidos programados", "🔄 Cruce manual entre equipos"],
        horizontal=True,
    )

    local, visita = None, None
    if modo == "📅 Próximos partidos programados" and agenda:
        opciones_agenda = [f"[{f}] {l} vs {v}" for f, l, v in agenda]
        partido_sel = st.selectbox("Elige el partido", opciones_agenda)
        _, local, visita = agenda[opciones_agenda.index(partido_sel)]
    else:
        if modo == "📅 Próximos partidos programados":
            st.info("No hay partidos programados en los próximos 4 días. Usa el cruce manual:")
        col1, col2 = st.columns(2)
        with col1:
            local = st.selectbox("Equipo Local", equipos, index=0)
        with col2:
            visita = st.selectbox("Equipo Visitante", equipos, index=min(1, len(equipos) - 1))

    if local and visita and local != visita:
        res = obtener_analisis_futbol_dict(
            local,
            visita,
            stats_equipos[local]["local"],
            stats_equipos[visita]["visita"],
            medias_liga,
        )

        st.divider()
        st.subheader(f"🏟️ {local} vs {visita}")

        # --- NUEVO BLOQUE VISUAL: RADIOGRAFÍA LOCAL VS VISITA ---
        s_loc = stats_equipos[local]["local"]
        s_vis = stats_equipos[visita]["visita"]
        with st.expander(
            "🔎 Ver rendimiento específico: Local en casa vs. Visitante fuera"
        ):
          col_info1, col_info2 = st.columns(2)
          with col_info1:
            st.markdown(f"**🏠 {local} (Jugando en casa)**")
            st.caption(
                f"• Promedio Goles: `{s_loc['goles_favor']:.2f}` a favor /"
                f" `{s_loc['goles_contra']:.2f}` en contra\n"
                f"• Córners: `{s_loc['corners_favor']:.1f}` | Tiros al arco:"
                f" `{s_loc['tiros_arco_favor']:.1f}` | Tarjetas:"
                f" `{s_loc['tarjetas_favor']:.1f}`"
            )
          with col_info2:
            st.markdown(f"**✈️ {visita} (Jugando de visitante)**")
            st.caption(
                f"• Promedio Goles: `{s_vis['goles_favor']:.2f}` a favor /"
                f" `{s_vis['goles_contra']:.2f}` en contra\n"
                f"• Córners: `{s_vis['corners_favor']:.1f}` | Tiros al arco:"
                f" `{s_vis['tiros_arco_favor']:.1f}` | Tarjetas:"
                f" `{s_vis['tarjetas_favor']:.1f}`"
            )

        st.markdown("### 🔥 Top 5 Sugerencias con Mayor Probabilidad")
        cols_top = st.columns(5)
        for i, (mercado, prob) in enumerate(res["top_picks"]):
            cols_top[i].metric(label=mercado, value=f"{prob*100:.1f}%")

        with st.expander("💾 Guardar una sugerencia de este partido en mi historial"):
            opciones_guardar = {
                f"{m} ({p*100:.1f}%)": (m, p) for m, p in res["top_picks"]
            }
            elegido = st.selectbox(
                "Selecciona el pronóstico a registrar",
                list(opciones_guardar.keys()),
                key="sel_fut",
            )
            if st.button("Registrar pronóstico", key="btn_fut"):
                m_sel, p_sel = opciones_guardar[elegido]
                guardar_en_historial("⚽ Fútbol", f"{local} vs {visita}", m_sel, p_sel)
                st.success(f"✅ Guardado: {m_sel}")

        st.divider()
        tab1, tab2, tab3, tab4 = st.tabs([
            "⚽ Goles & 1X2",
            "🚩 Tiros de Esquina",
            "🎯 Tiros al Arco",
            "🟨 Tarjetas",
        ])

        with tab1:
            c1, c2, c3, c4 = st.columns(4)
            c1.metric(f"Gana {local}", f"{res['goles']['1']*100:.1f}%")
            c2.metric("Empate (X)", f"{res['goles']['X']*100:.1f}%")
            c3.metric(f"Gana {visita}", f"{res['goles']['2']*100:.1f}%")
            c4.metric("Ambos Anotan (BTTS)", f"{res['goles']['btts']*100:.1f}%")
            st.write(
                f"**Goles esperados (xG):** {local} `{res['goles']['local']:.2f}`"
                f" — `{res['goles']['visita']:.2f}` {visita} (Total:"
                f" `{res['goles']['total']:.2f}`)"
            )
            st.table(
                pd.DataFrame([
                    {
                        "Línea": f"Más / Menos {l} goles",
                        "Más (Over)": f"{p*100:.1f}%",
                        "Menos (Under)": f"{(1-p)*100:.1f}%",
                    }
                    for l, p in res["goles"]["lineas"].items()
                ])
            )

        with tab2:
            st.write(
                f"**Córners esperados:** {local} `{res['corners']['local']:.1f}` —"
                f" `{res['corners']['visita']:.1f}` {visita} (Total:"
                f" `{res['corners']['total']:.1f}`)"
            )
            st.table(
                pd.DataFrame([
                    {
                        "Línea": f"Más / Menos {l} córners",
                        "Más (Over)": f"{p*100:.1f}%",
                        "Menos (Under)": f"{(1-p)*100:.1f}%",
                    }
                    for l, p in res["corners"]["lineas"].items()
                ])
            )

        with tab3:
            st.write(
                f"**Tiros al arco esperados:** {local}"
                f" `{res['tiros_arco']['local']:.1f}` —"
                f" `{res['tiros_arco']['visita']:.1f}` {visita} (Total:"
                f" `{res['tiros_arco']['total']:.1f}`)"
            )
            st.table(
                pd.DataFrame([
                    {
                        "Línea": f"Más / Menos {l} tiros al arco",
                        "Más (Over)": f"{p*100:.1f}%",
                        "Menos (Under)": f"{(1-p)*100:.1f}%",
                    }
                    for l, p in res["tiros_arco"]["lineas"].items()
                ])
            )

        with tab4:
            st.write(
                f"**Tarjetas esperadas:** {local} `{res['tarjetas']['local']:.1f}`"
                f" — `{res['tarjetas']['visita']:.1f}` {visita} (Total:"
                f" `{res['tarjetas']['total']:.1f}`)"
            )
            st.table(
                pd.DataFrame([
                    {
                        "Línea": f"Más / Menos {l} tarjetas",
                        "Más (Over)": f"{p*100:.1f}%",
                        "Menos (Under)": f"{(1-p)*100:.1f}%",
                    }
                    for l, p in res["tarjetas"]["lineas"].items()
                ])
            )

# =====================================================================
# 2. SECCIÓN NBA
# =====================================================================
elif menu == "🏀 NBA":
    equipos, stats_nba, media_nba, cartelera = cargar_nba()

    if not equipos:
        st.warning("No se encontraron datos recientes de NBA.")
        st.stop()

    modo_nba = st.radio(
        "Modo de selección",
        ["📅 Cartelera de Hoy / Mañana", "🔄 Cruce manual"],
        horizontal=True,
    )

    local, visita = None, None
    if modo_nba == "📅 Cartelera de Hoy / Mañana" and cartelera:
        opciones_nba = [f"[{f}] {l} vs {v}" for f, l, v in cartelera]
        juego_sel = st.selectbox("Elige el juego", opciones_nba)
        _, local, visita = cartelera[opciones_nba.index(juego_sel)]
    else:
        col1, col2 = st.columns(2)
        with col1:
            local = st.selectbox("Franquicia Local", equipos, index=0)
        with col2:
            visita = st.selectbox("Franquicia Visitante", equipos, index=min(1, len(equipos) - 1))

    if local and visita and local != visita:
        ventaja_local = 2.5
        ataque_l = stats_nba[local]["pts_favor"] / media_nba
        defensa_l = stats_nba[local]["pts_contra"] / media_nba
        ataque_v = stats_nba[visita]["pts_favor"] / media_nba
        defensa_v = stats_nba[visita]["pts_contra"] / media_nba

        pts_l = (ataque_l * defensa_v * media_nba) + (ventaja_local / 2)
        pts_v = (ataque_v * defensa_l * media_nba) - (ventaja_local / 2)
        total_esp = pts_l + pts_v
        diff = pts_l - pts_v

        prob_l = float(1 - norm.cdf(0, loc=diff, scale=11.5))
        prob_v = 1 - prob_l

        st.divider()
        st.subheader(f"🏀 {local} vs {visita}")

        c1, c2, c3, c4 = st.columns(4)
        c1.metric(f"Gana {local}", f"{prob_l*100:.1f}%", f"{pts_l:.1f} pts proj.")
        c2.metric(f"Gana {visita}", f"{prob_v*100:.1f}%", f"{pts_v:.1f} pts proj.")
        c3.metric("Total Proyectado", f"{total_esp:.1f} pts")
        favorito = local if diff > 0 else visita
        c4.metric("Hándicap Justo", f"{favorito} -{abs(diff):.1f}")

        linea_base = round(total_esp)
        candidatos_nba = [
            (f"Gana {local}", prob_l),
            (f"Gana {visita}", prob_v),
        ]
        filas_nba = []
        for linea in [linea_base - 5.5, linea_base - 0.5, linea_base + 4.5]:
            p_over = float(1 - norm.cdf(linea, loc=total_esp, scale=15.5))
            candidatos_nba.append((f"Más de {linea:.1f} pts", p_over))
            candidatos_nba.append((f"Menos de {linea:.1f} pts", 1 - p_over))
            filas_nba.append({
                "Línea de Puntos": f"{linea:.1f} pts",
                "Más (Over)": f"{p_over*100:.1f}%",
                "Menos (Under)": f"{(1-p_over)*100:.1f}%",
            })

        for eq, pts_esp in [(local, pts_l), (visita, pts_v)]:
            linea_eq = round(pts_esp) - 0.5
            p_eq = float(1 - norm.cdf(linea_eq, loc=pts_esp, scale=11.0))
            candidatos_nba.append((f"{eq} Más de {linea_eq:.1f} pts", p_eq))
            candidatos_nba.append((f"{eq} Menos de {linea_eq:.1f} pts", 1 - p_eq))

        with st.expander("💾 Guardar una sugerencia de este juego en mi historial"):
            candidatos_nba.sort(key=lambda x: x[1], reverse=True)
            opc_nba = {f"{m} ({p*100:.1f}%)": (m, p) for m, p in candidatos_nba}
            el_nba = st.selectbox("Selecciona el pronóstico", list(opc_nba.keys()), key="sel_nba")
            if st.button("Registrar pronóstico", key="btn_nba"):
                m_sel, p_sel = opc_nba[el_nba]
                guardar_en_historial("🏀 NBA", f"{local} vs {visita}", m_sel, p_sel)
                st.success(f"✅ Guardado: {m_sel}")

        st.markdown("### 🔥 Líneas de Puntos Totales (Over / Under)")
        st.table(pd.DataFrame(filas_nba))

# =====================================================================
# 3. SECCIÓN TENIS
# =====================================================================
elif menu == "🎾 Tenis":
    tour_nombre = st.sidebar.selectbox("Circuito", list(TOURS_TENIS.keys()))
    tour_cod = TOURS_TENIS[tour_nombre]

    jugadores, stats_tenis, agenda_tenis = cargar_tenis(tour_cod)

    if not jugadores:
        st.warning("No se encontraron partidos recientes en este circuito (puede haber descanso de temporada).")
        st.stop()

    modo_tenis = st.radio(
        "Modo de selección",
        ["📅 Partidos programados", "🔄 Cruce manual entre tenistas"],
        horizontal=True,
    )

    j1, j2 = None, None
    if modo_tenis == "📅 Partidos programados" and agenda_tenis:
        opc_t = [f"[{f}] {a} vs {b}" for f, a, b in agenda_tenis]
        sel_t = st.selectbox("Elige el partido", opc_t)
        _, j1, j2 = agenda_tenis[opc_t.index(sel_t)]
    else:
        if modo_tenis == "📅 Partidos programados":
            st.info("No hay partidos programados hoy/mañana en el radar. Usa el cruce manual:")
        col1, col2 = st.columns(2)
        with col1:
            j1 = st.selectbox("Tenista 1", jugadores, index=0)
        with col2:
            j2 = st.selectbox("Tenista 2", jugadores, index=min(1, len(jugadores) - 1))

    if j1 and j2 and j1 != j2:
        res_t = calcular_pronostico_tenis(j1, j2, stats_tenis[j1], stats_tenis[j2])

        st.divider()
        st.subheader(f"🎾 {j1} vs {j2}")

        c1, c2, c3, c4 = st.columns(4)
        c1.metric(f"Gana {j1}", f"{res_t['prob_j1']*100:.1f}%")
        c2.metric(f"Gana {j2}", f"{res_t['prob_j2']*100:.1f}%")
        c3.metric("Total Games Proy.", f"{res_t['games_esperados']:.1f}")
        c4.metric("Se define en 2 Sets", f"{res_t['prob_2_sets']*100:.1f}%")

        candidatos_t = [
            (f"Gana {j1}", res_t["prob_j1"]),
            (f"Gana {j2}", res_t["prob_j2"]),
            ("Partido a 2 Sets", res_t["prob_2_sets"]),
        ]
        filas_t = []
        for l, p_ov in res_t["lineas_games"].items():
            candidatos_t.append((f"Más de {l} games", p_ov))
            candidatos_t.append((f"Menos de {l} games", 1 - p_ov))
            filas_t.append({
                "Línea de Games": f"{l} games",
                "Más (Over)": f"{p_ov*100:.1f}%",
                "Menos (Under)": f"{(1-p_ov)*100:.1f}%",
            })

        with st.expander("💾 Guardar una sugerencia de este partido en mi historial"):
            candidatos_t.sort(key=lambda x: x[1], reverse=True)
            opc_ten = {f"{m} ({p*100:.1f}%)": (m, p) for m, p in candidatos_t}
            el_ten = st.selectbox("Selecciona el pronóstico", list(opc_ten.keys()), key="sel_ten")
            if st.button("Registrar pronóstico", key="btn_ten"):
                m_sel, p_sel = opc_ten[el_ten]
                guardar_en_historial("🎾 Tenis", f"{j1} vs {j2}", m_sel, p_sel)
                st.success(f"✅ Guardado: {m_sel}")

        st.markdown("### 🔥 Líneas de Games Totales (Over / Under)")
        st.table(pd.DataFrame(filas_t))

# =====================================================================
# 4. SECCIÓN HISTORIAL DE ACIERTOS (CHECKLIST INTERACTIVO)
# =====================================================================
elif menu == "📝 Historial de Aciertos":
    st.subheader("📝 Seguimiento de Pronósticos y Efectividad")

    if not os.path.exists(ARCHIVO_HISTORIAL):
        st.info("Aún no has guardado ningún pronóstico. Entra a Fútbol, NBA o Tenis y usa el botón '💾 Guardar una sugerencia' para empezar a medir tu efectividad.")
    else:
        df_hist = pd.read_csv(ARCHIVO_HISTORIAL)

        total_reg = len(df_hist)
        acertados = int(df_hist["Acertado"].sum())
        tasa = (acertados / total_reg * 100) if total_reg > 0 else 0.0

        m1, m2, m3 = st.columns(3)
        m1.metric("Total Pronósticos Guardados", total_reg)
        m2.metric("Acertados ✅", acertados)
        m3.metric("Efectividad Global", f"{tasa:.1f}%")

        st.divider()
        st.write("Marca la casilla **Acertado** cuando termine el partido y haz clic en **Guardar cambios**:")

        df_editado = st.data_editor(
            df_hist,
            column_config={
                "Acertado": st.column_config.CheckboxColumn(
                    "¿Acertado? ✅",
                    help="Marca esta casilla si el pronóstico se cumplió",
                    default=False,
                )
            },
            disabled=["Fecha", "Deporte", "Partido", "Pronóstico", "Probabilidad"],
            use_container_width=True,
            num_rows="dynamic",
        )

        if st.button("💾 Guardar cambios en el historial"):
            df_editado.to_csv(ARCHIVO_HISTORIAL, index=False)
            st.success("✅ Historial actualizado. Recargando métricas...")
            st.rerun()