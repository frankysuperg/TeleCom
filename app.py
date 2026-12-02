"""Interfaz Streamlit del Simulador y Recomendador de Enlaces (Persona 2).

Ejecutar:  streamlit run app.py
Usa el contrato del motor (Persona 1):
    motor.evaluar(entrada) y motor.curva_atenuacion(medio_id, distancia_max_m)
"""
import json
import os

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import motor

BASE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(BASE, "escenarios.json"), encoding="utf-8") as _f:
    ESCENARIOS = json.load(_f)

PARAMS = motor._D["parametros_dispositivos_mbps"]
META = motor._D["meta"]

st.set_page_config(page_title="Recomendador de enlaces", page_icon="📡", layout="wide")


with open(os.path.join(BASE, "interfaz.css"), encoding="utf-8") as estilos:
    st.html(f"<style>{estilos.read()}</style>")


def mostrar_grafica(figura, altura):
    figura.update_layout(
        height=altura, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#252a32", size=12),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
    )
    figura.update_xaxes(gridcolor="#e6e8eb", automargin=True)
    figura.update_yaxes(gridcolor="#e6e8eb", automargin=True)
    st.plotly_chart(figura, width="stretch", theme=None)


# ------------------------------------------------------------------ estado
def aplicar_escenario(nombre):
    """Copia un escenario de escenarios.json a los widgets del panel."""
    e = ESCENARIOS[nombre]["entrada"]
    d, c = e["dispositivos"], e["condiciones"]
    st.session_state.update(
        pcs=d["pcs"], camaras_ip=d["camaras_ip"], videollamadas=d["videollamadas"],
        servidores=d["servidores"], distancia_m=int(e["distancia_m"]),
        alta_emi=c["alta_emi"], imposible_cablear=not c["se_puede_cablear"],
        linea_de_vista=c["linea_de_vista"], priorizar_presupuesto=c["priorizar_presupuesto"],
    )


def _cargar():
    aplicar_escenario(st.session_state["preset"])


if "pcs" not in st.session_state:
    aplicar_escenario(next(iter(ESCENARIOS)))
st.session_state.setdefault("w_costo", 30)
st.session_state.setdefault("w_margen", 30)
st.session_state.setdefault("w_fiab", 40)


def fmt_dist(m):
    return f"{m:,.0f} m" if m < 1000 else f"{m / 1000:,.2f} km"


def fmt_mbps(x):
    return f"{x / 1000:g} Gbps" if x >= 1000 else f"{x:g} Mbps"


def mxn(x):
    return f"${x:,.0f}"


# ------------------------------------------------------------ panel de control
with st.sidebar:
    st.title("📡 Panel de control")

    st.subheader("Escenarios de ejemplo")
    st.selectbox("Escenario", list(ESCENARIOS), key="preset",
                 format_func=lambda k: ESCENARIOS[k]["descripcion"])
    st.button("Cargar escenario", on_click=_cargar, width="stretch")

    st.subheader("Dispositivos")
    izq, der = st.columns(2)
    izq.number_input("PCs de oficina", 0, 5000, step=1, key="pcs",
                    help=f"Consumo supuesto: {PARAMS['pc']['valor']} Mbps c/u")
    der.number_input("Cámaras IP 4K / HD", 0, 5000, step=1, key="camaras_ip",
                    help=f"Consumo supuesto: {PARAMS['camara_ip']['valor']} Mbps c/u")
    izq.number_input("Videollamadas simultáneas", 0, 5000, step=1, key="videollamadas",
                    help=f"Consumo: {PARAMS['videollamada']['valor']} Mbps c/u (Zoom 1080p)")
    der.number_input("Servidores", 0, 5000, step=1, key="servidores",
                    help=f"Consumo supuesto: {PARAMS['servidor']['valor']} Mbps c/u")

    st.subheader("Enlace")
    st.slider("Distancia del enlace", 10, 20000, step=10, key="distancia_m",
              format="%d m")
    st.caption(f"= {fmt_dist(st.session_state['distancia_m'])}")

    st.subheader("Condiciones")
    st.checkbox("Alta interferencia electromagnética (EMI)", key="alta_emi")
    st.checkbox("Terreno imposible de cablear", key="imposible_cablear")
    st.checkbox("Línea de vista despejada (LOS)", key="linea_de_vista")
    st.checkbox("Priorizar bajo presupuesto", key="priorizar_presupuesto")

    with st.expander("Pesos del ranking (opcional)"):
        usar_pesos = st.toggle("Ajustar pesos manualmente", key="usar_pesos")
        st.slider("Costo", 0, 100, key="w_costo", disabled=not usar_pesos)
        st.slider("Margen de ancho de banda", 0, 100, key="w_margen", disabled=not usar_pesos)
        st.slider("Fiabilidad (EMI)", 0, 100, key="w_fiab", disabled=not usar_pesos)
        st.caption("Se normalizan solos para sumar 100 %. Si no los ajustas, el motor "
                   "usa los pesos por defecto (o los de 'priorizar presupuesto').")

# ------------------------------------------------------------------ evaluación
ss = st.session_state
entrada = {
    "dispositivos": {"pcs": ss["pcs"], "camaras_ip": ss["camaras_ip"],
                     "videollamadas": ss["videollamadas"], "servidores": ss["servidores"]},
    "distancia_m": ss["distancia_m"],
    "condiciones": {"alta_emi": ss["alta_emi"], "se_puede_cablear": not ss["imposible_cablear"],
                    "linea_de_vista": ss["linea_de_vista"],
                    "priorizar_presupuesto": ss["priorizar_presupuesto"]},
}
if ss.get("usar_pesos"):
    if ss["w_costo"] + ss["w_margen"] + ss["w_fiab"] == 0:
        st.sidebar.warning("Los tres pesos están en 0: se usan los pesos por defecto.")
    else:
        entrada["pesos"] = {"costo": ss["w_costo"], "margen": ss["w_margen"],
                            "fiabilidad": ss["w_fiab"]}

try:
    r = motor.evaluar(entrada)
except ValueError as err:
    st.error(f"Entrada inválida: {err}")
    st.stop()

viables, descartados = r["viables"], r["descartados"]
bw = r["ancho_banda_requerido_mbps"]
d = entrada["distancia_m"]

# ------------------------------------------------------------------- dashboard
st.title("Simulador y recomendador de enlaces de telecomunicaciones")
st.caption("Unidad 2 · 2.1 Medios guiados y 2.2 Medios no guiados · motor de reglas, sin IA")

m1, m2, m3, m4 = st.container(key="resumen").columns([1.15, 1, 1, 1.45])
m1.metric("Ancho de banda requerido", fmt_mbps(bw))
m2.metric("Medios viables", len(viables))
m3.metric("Medios descartados", len(descartados))
rec = next((v for v in viables if v["id"] == r["recomendado"]), None)
m4.metric("Recomendado", rec["medio"] if rec else "Ninguno")

with st.expander("¿Cómo se calculó el ancho de banda?"):
    db = r["desglose_ancho_banda"]
    nombres = {"pcs": "PCs", "camaras_ip": "Cámaras IP",
               "videollamadas": "Videollamadas", "servidores": "Servidores"}
    tabla = pd.DataFrame(
        [{"Dispositivo": nombres[k], "Cantidad": entrada["dispositivos"][k], "Tráfico (Mbps)": v}
         for k, v in db["por_dispositivo_mbps"].items()])
    st.dataframe(tabla, hide_index=True, width="stretch")
    st.markdown(
        f"Suma base **{db['suma_base_mbps']} Mbps** × simultaneidad **{db['factor_simultaneidad']}** "
        f"× margen técnico **{db['margen_tecnico']}** = **{bw} Mbps**")

if not viables:
    st.error("Ningún medio cumple los requisitos de este escenario. "
             "Revisa abajo por qué se descartó cada uno y qué condición podrías relajar.")

# ----------------------------------------------------------------- ranking
if viables:
    st.header("Ranking de medios viables")
    medallas = ["🥇", "🥈", "🥉"]
    for i, v in enumerate(viables):
        with st.container(key=f"medio_fila_{i}"):
            c0, c1, c2, c3, c4 = st.columns([3, 1.2, 1.4, 1.4, 1.4])
            c0.markdown(f"### {medallas[i] if i < 3 else f'#{i + 1}'} {v['medio']}")
            c0.caption(f"Tema {v['tema']} · {'Guiado' if v['tipo'] == 'guiado' else 'No guiado'}")
            c1.metric("Puntaje", f"{v['puntaje']:.1f}")
            c2.metric("Costo total", mxn(v["costo_mxn"]))
            c3.metric("Capacidad", fmt_mbps(v["capacidad_mbps"]))
            c4.metric("Margen BW", fmt_mbps(v["margen_mbps"]))
            with st.expander("Detalle del costo, enlace y puntaje"):
                a, b = st.columns(2)
                cd = v["costo_desglose"]
                a.markdown("**Costo aproximado (MXN)**")
                a.markdown(f"- Equipo / instalación fija: {mxn(cd['equipo_mxn'])}\n"
                           f"- Cable ({fmt_dist(d)}): {mxn(cd['cable_mxn'])}\n"
                           f"- **Total: {mxn(v['costo_mxn'])}**")
                if v["atenuacion_total_db"] is not None:
                    a.markdown(f"**Atenuación total:** {v['atenuacion_total_db']} dB")
                if v["fspl_db"] is not None:
                    a.markdown(f"**Pérdida en espacio libre (FSPL):** {v['fspl_db']} dB")
                    det = v["detalle_enlace"]
                    if det.get("mcs"):
                        a.markdown(f"**Modulación elegida:** {det['mcs']} · "
                                   f"Prx {det['prx_dbm']} dBm")
                b.markdown("**Subpuntajes (0-100)**")
                for k, nombre in (("costo", "Costo"), ("margen", "Margen de ancho de banda"),
                                  ("fiabilidad", "Fiabilidad")):
                    b.progress(v["subpuntajes"][k] / 100,
                               text=f"{nombre}: {v['subpuntajes'][k]} (peso {r['pesos_usados'][k]:.0%})")
                if v["confianza_datos"] != "alta":
                    st.warning(f"Confianza de los datos: **{v['confianza_datos']}**. "
                               + ("; ".join(v["por_verificar"]) if v["por_verificar"] else ""))

    # ------------------------------------------------------------- gráficas
    st.header("Gráficas")
    g1, g2 = st.columns(2)

    with g1.container(key="grafica_costo"):
        st.subheader("Costo total vs. capacidad")
        df = pd.DataFrame([{"Medio": v["medio"], "Costo (MXN)": v["costo_mxn"],
                            "Capacidad (Mbps)": v["capacidad_mbps"], "Puntaje": v["puntaje"],
                            "Tipo": "Guiado" if v["tipo"] == "guiado" else "No guiado"}
                           for v in viables])
        log_y = st.toggle("Escala logarítmica en capacidad", value=True, key="log_y")
        fig = px.scatter(df, x="Costo (MXN)", y="Capacidad (Mbps)", color="Tipo", text="Medio",
                         size="Puntaje", size_max=28, log_y=log_y,
                         color_discrete_map={"Guiado": "#648edb", "No guiado": "#9ab713"},
                         hover_data={"Puntaje": ":.1f"})
        fig.update_traces(textposition="top center")
        fig.add_hline(y=bw, line_dash="dash", line_color="red",
                      annotation_text=f"Requerido: {bw} Mbps", annotation_position="bottom right")
        fig.update_layout(margin=dict(t=10, b=10), legend_title_text="")
        mostrar_grafica(fig, 310)

    with g2.container(key="grafica_curva"):
        st.subheader("Curva de atenuación")
        opciones = {v["id"]: v["medio"] for v in viables}
        elegido = st.selectbox("Medio a graficar", list(opciones), format_func=opciones.get,
                               index=0, key="medio_curva")
        curva = motor.curva_atenuacion(elegido, d)
        fig2 = go.Figure(go.Scatter(x=curva["x_m"], y=curva["y_db"], mode="lines",
                                    name=opciones[elegido], line=dict(color="#648edb", width=3)))
        fig2.add_trace(go.Scatter(x=[curva["x_m"][-1]], y=[curva["y_db"][-1]], mode="markers+text",
                                  text=[f"{curva['y_db'][-1]:.1f} dB"], textposition="top left",
                                  marker=dict(size=10), showlegend=False))
        fig2.update_layout(xaxis_title="Distancia (m)", yaxis_title="Pérdida (dB)",
                           margin=dict(t=10, b=10), showlegend=False)
        mostrar_grafica(fig2, 310)
        st.caption(curva["etiqueta"])

    with st.container(key="grafica_puntaje"):
        st.subheader("¿Por qué ganó este medio?")
        pu = r["pesos_usados"]
        filas = []
        for v in viables:
            for k, nombre in (("costo", "Costo"), ("margen", "Margen BW"), ("fiabilidad", "Fiabilidad")):
                filas.append({"Medio": v["medio"], "Criterio": nombre,
                              "Aporte al puntaje": round(pu[k] * v["subpuntajes"][k], 1)})
        fig3 = px.bar(pd.DataFrame(filas), x="Aporte al puntaje", y="Medio", color="Criterio",
                      orientation="h", barmode="stack",
                      color_discrete_sequence=["#d5e940", "#91b5f6", "#a5acb8"])
        fig3.update_layout(margin=dict(t=10, b=10), legend_title_text="",
                           yaxis=dict(categoryorder="total ascending"))
        mostrar_grafica(fig3, max(225, 32 * len(viables) + 95))

# -------------------------------------------------------------- descartados
st.header("Medios descartados")
with st.expander(f"Ver por qué se descartaron {len(descartados)} medios", expanded=not viables):
    if not descartados:
        st.success("Ningún medio fue descartado.")
    for x in descartados:
        st.markdown(f"**{x['medio']}** (tema {x['tema']}) — ❌ {x['motivo']}")
        if len(x["motivos"]) > 1:
            st.caption("Otros motivos: " + "; ".join(x["motivos"][1:]))

st.divider()
st.caption(f"Precios en {META['moneda']} · consultados el {META['fecha_consulta']} · "
           f"{META['aviso']} Fuentes y datos por verificar en FUENTES.md.")
