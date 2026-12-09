"""Interfaz Streamlit del Simulador y Recomendador de Enlaces (Persona 2).

Ejecutar:  streamlit run app.py
Usa el contrato del motor (Persona 1):
    motor.evaluar(entrada) y motor.curva_atenuacion(medio_id, distancia_max_m)
"""
import importlib
import json
import os

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import motor

importlib.reload(motor)

BASE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(BASE, "escenarios.json"), encoding="utf-8") as _f:
    ESCENARIOS = json.load(_f)
with open(os.path.join(BASE, "explicaciones.json"), encoding="utf-8") as _f:
    EXPLICACIONES = json.load(_f)

TIPOS_DE_MEDIO = {
    "utp_cat5e": "Par trenzado",
    "utp_cat6": "Par trenzado",
    "utp_cat6a": "Par trenzado",
    "coax_rg59": "Cable coaxial",
    "coax_rg6": "Cable coaxial",
    "fibra_om3": "Fibra óptica",
    "fibra_os2": "Fibra óptica",
    "wifi6": "Radio de red local (Wi-Fi)",
    "radio_5ghz": "Radioenlace punto a punto",
    "microondas_24ghz": "Microondas terrestres",
}

PARAMS = motor._D["parametros_dispositivos_mbps"]
META = motor._D["meta"]

st.set_page_config(page_title="Recomendador de enlaces", page_icon="📡",
                   layout="wide", initial_sidebar_state="expanded")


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
def aplicar_escenario(e):
    """Restaura las entradas y la ponderación en una sola actualización."""
    d, c = e["dispositivos"], e["condiciones"]
    pesos = e.get("pesos", {})
    st.session_state.update(
        pcs=d["pcs"], camaras_ip=d["camaras_ip"], videollamadas=d["videollamadas"],
        servidores=d["servidores"], distancia_m=int(e["distancia_m"]),
        distancia_exacta=int(e["distancia_m"]),
        alta_emi=c["alta_emi"], imposible_cablear=not c["se_puede_cablear"],
        linea_de_vista=c["linea_de_vista"], priorizar_presupuesto=c["priorizar_presupuesto"],
        usar_pesos=bool(pesos), w_costo=pesos.get("costo", 30),
        w_margen=pesos.get("margen", 30), w_fiab=pesos.get("fiabilidad", 40),
    )
    st.session_state.pop("medio_curva", None)


def sincronizar_distancia(origen, destino):
    st.session_state[destino] = st.session_state[origen]


def _cargar():
    aplicar_escenario(ESCENARIOS[st.session_state["preset"]]["entrada"])


if "pcs" not in st.session_state:
    aplicar_escenario(next(iter(ESCENARIOS.values()))["entrada"])


def fmt_dist(m):
    return f"{m:,.0f} m" if m < 1000 else f"{m / 1000:,.2f} km"


def fmt_mbps(x):
    return f"{x / 1000:g} Gbps" if x >= 1000 else f"{x:g} Mbps"


def ayuda(*puntos):
    """Una idea por viñeta. Escapa el símbolo monetario para Markdown."""
    return "\n".join("- " + punto.replace("$", r"\$") for punto in puntos)


def mxn(x):
    return f"${x:,.2f}"


# ------------------------------------------------- mis escenarios (guardados)
RUTA_MIS_ESCENARIOS = os.path.join(BASE, "mis_escenarios.json")


def entrada_actual():
    """Lee el panel de control y arma el escenario tal como lo usa el motor."""
    ss = st.session_state
    e = {
        "dispositivos": {"pcs": ss["pcs"], "camaras_ip": ss["camaras_ip"],
                         "videollamadas": ss["videollamadas"], "servidores": ss["servidores"]},
        "distancia_m": ss["distancia_m"],
        "condiciones": {"alta_emi": ss["alta_emi"], "se_puede_cablear": not ss["imposible_cablear"],
                        "linea_de_vista": ss["linea_de_vista"],
                        "priorizar_presupuesto": ss["priorizar_presupuesto"]},
    }
    if ss.get("usar_pesos") and ss["w_costo"] + ss["w_margen"] + ss["w_fiab"] > 0:
        e["pesos"] = {"costo": ss["w_costo"], "margen": ss["w_margen"], "fiabilidad": ss["w_fiab"]}
    return e


def leer_mis_escenarios():
    try:
        with open(RUTA_MIS_ESCENARIOS, encoding="utf-8") as f:
            datos = json.load(f)
    except (OSError, ValueError):
        return {}
    return datos if isinstance(datos, dict) else {}


def escribir_mis_escenarios(datos):
    tmp = RUTA_MIS_ESCENARIOS + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=2)
    os.replace(tmp, RUTA_MIS_ESCENARIOS)


@st.dialog("Mis escenarios", width="large")
def dialogo_mis_escenarios():
    nombre = st.text_input("Nombre del escenario", key="nombre_escenario",
                           placeholder="Ej. Oficina sucursal norte", max_chars=60)
    if st.button("Guardar con este nombre", type="primary", width="stretch"):
        nombre = nombre.strip()
        if not nombre:
            st.error("Escribe un nombre para el escenario.")
        else:
            datos = leer_mis_escenarios()
            existia = nombre in datos
            datos[nombre] = entrada_actual()
            escribir_mis_escenarios(datos)
            st.success(f"Escenario «{nombre}» " + ("actualizado." if existia else "guardado."))
    st.caption("Se guardan los dispositivos, la distancia, las condiciones y los pesos "
               "que están ahora en el panel de control.")

    st.divider()
    st.subheader("Escenarios guardados")
    datos = leer_mis_escenarios()
    if not datos:
        st.caption("Todavía no has guardado ningún escenario.")
    for i, (nom, e) in enumerate(datos.items()):
        col_info, col_cargar, col_borrar = st.columns([5, 2, 2], vertical_alignment="center")
        try:
            d = e["dispositivos"]
            resumen = (f"{d['pcs']} PCs · {d['camaras_ip']} cámaras · {d['videollamadas']} videollamadas · "
                       f"{d['servidores']} servidores · {fmt_dist(e['distancia_m'])}")
        except (KeyError, TypeError):
            resumen = "Datos incompletos"
        col_info.markdown(f"**{nom}**")
        col_info.caption(resumen)
        if col_cargar.button("Cargar", key=f"mis_cargar_{i}", width="stretch"):
            try:
                aplicar_escenario(e)
            except (KeyError, TypeError, ValueError):
                st.error("Este escenario guardado está dañado y no se pudo cargar.")
            else:
                st.rerun()
        if col_borrar.button("Eliminar", key=f"mis_borrar_{i}", width="stretch"):
            datos.pop(nom, None)
            escribir_mis_escenarios(datos)
            st.rerun(scope="fragment")


# ------------------------------------------------------------ panel de control
with st.sidebar:
    st.title("Escenarios")
    st.markdown("<div style='height: 2.5rem'></div>", unsafe_allow_html=True)
    st.selectbox("Escenario", list(ESCENARIOS), key="preset", label_visibility="collapsed",
                 format_func=lambda k: ESCENARIOS[k]["descripcion"])
    st.markdown("<div style='height: 1.5rem'></div>", unsafe_allow_html=True)
    st.button("Cargar escenario", on_click=_cargar, width="stretch")
    if st.button("Guardar o cargar mi escenario", width="stretch"):
        dialogo_mis_escenarios()

    st.markdown("<div style='height: 1.5rem'></div>", unsafe_allow_html=True)
    st.subheader("Dispositivos")
    st.markdown("<div style='height: 2.5rem'></div>", unsafe_allow_html=True)
    dispositivos = st.container(key="contadores_dispositivos")
    dispositivos.number_input("PCs de oficina", 0, 5000, step=1, key="pcs",
                    help=ayuda(f"Consumo supuesto por unidad: **{PARAMS['pc']['valor']} Mbps**."))
    dispositivos.number_input("Cámaras IP (1080p)", 0, 5000, step=1, key="camaras_ip",
                    help=ayuda(f"Consumo supuesto por unidad: **{PARAMS['camara_ip']['valor']} Mbps**."))
    dispositivos.number_input("Videollamadas", 0, 5000, step=1, key="videollamadas",
                    help=ayuda(f"Por llamada: **{PARAMS['videollamada']['valor']} Mbps**.", "Referencia: Zoom a **1080p**."))
    dispositivos.number_input("Servidores", 0, 5000, step=1, key="servidores",
                    help=ayuda(f"Consumo supuesto por unidad: **{PARAMS['servidor']['valor']} Mbps**."))

    st.markdown("<div style='height: 1.5rem'></div>", unsafe_allow_html=True)
    st.subheader("Enlace")
    st.markdown("<div style='height: 1.5rem'></div>", unsafe_allow_html=True)
    st.session_state.setdefault("distancia_exacta", st.session_state["distancia_m"])
    st.slider("Distancia del enlace", 10, 20000, step=1, key="distancia_m",
              format="%d m", on_change=sincronizar_distancia, args=("distancia_m", "distancia_exacta"))
    st.number_input("Distancia exacta (m)", 10, 20000, step=1, key="distancia_exacta",
                    on_change=sincronizar_distancia, args=("distancia_exacta", "distancia_m"))

    st.markdown("<div style='height: 1.5rem'></div>", unsafe_allow_html=True)
    st.subheader("Condiciones")
    st.markdown("<div style='height: 1.5rem'></div>", unsafe_allow_html=True)
    st.checkbox("Alta interferencia electromagnética (EMI)", key="alta_emi")
    st.checkbox("Terreno imposible de cablear", key="imposible_cablear")
    st.checkbox("Línea de vista despejada (LOS)", key="linea_de_vista")
    st.checkbox("Priorizar bajo presupuesto", key="priorizar_presupuesto")

    with st.expander("Pesos del ranking (opcional)"):
        usar_pesos = st.toggle("Ajustar pesos manualmente", key="usar_pesos")
        st.slider("Costo", 0, 100, key="w_costo", disabled=not usar_pesos)
        st.slider("Margen de ancho de banda", 0, 100, key="w_margen", disabled=not usar_pesos)
        st.slider("Resistencia a EMI", 0, 100, key="w_fiab", disabled=not usar_pesos)
        st.caption("Los tres valores se convierten en porcentajes. Por ejemplo, si son iguales, cada criterio cuenta un tercio. "
                   "Con el ajuste manual apagado se usan los pesos del escenario.")

# ------------------------------------------------------------------ evaluación
ss = st.session_state
entrada = entrada_actual()
if ss.get("usar_pesos") and ss["w_costo"] + ss["w_margen"] + ss["w_fiab"] == 0:
    st.sidebar.warning("Los tres pesos están en 0: se usan los pesos por defecto.")

try:
    r = motor.evaluar(entrada)
except ValueError as err:
    st.error(f"Entrada inválida: {err}")
    st.stop()

viables, descartados = r["viables"], r["descartados"]
bw = r["ancho_banda_requerido_mbps"]
d = entrada["distancia_m"]

def motivos_recomendacion(medio, condiciones, distancia, demanda):
    ficha = motor.MEDIOS[medio["id"]]
    motivos = [f"A **{fmt_dist(distancia)}**, {medio['medio']} ofrece **{fmt_mbps(medio['capacidad_mbps'])}** "
               f"para una demanda de **{fmt_mbps(demanda)}**. Quedan **{fmt_mbps(medio['margen_mbps'])}** disponibles."]
    tipo = TIPOS_DE_MEDIO[medio["id"]]
    if tipo == "Par trenzado":
        motivos.append("Los pares de cobre trenzados permiten conectar puertos Ethernet. El trenzado ayuda "
                       "a que el ruido externo afecte de forma parecida a ambos hilos. El receptor compara sus "
                       "voltajes y así reduce ese ruido. Esto resulta adecuado para este tramo sin alta interferencia declarada.")
    elif tipo == "Cable coaxial":
        motivos.append("El conductor central lleva la señal y una malla metálica ayuda a protegerla de interferencias. "
                       "Los extensores de ambos extremos permiten usar el coaxial para este enlace Ethernet.")
    elif medio["id"] == "fibra_os2":
        motivos.append("La fibra monomodo guía los pulsos de luz en un solo modo. Esto evita que se ensanchen "
                       "por viajar en varios modos y permite distinguir los bits a grandes distancias.")
    elif medio["id"] == "fibra_om3":
        motivos.append("La fibra multimodo transporta los datos como pulsos de luz. Dentro del alcance de los "
                       "convertidores, el receptor puede distinguir esos pulsos aunque la luz viaje por varios modos.")
    elif medio["id"] == "wifi6":
        motivos.append("Wi-Fi conecta por radio a los equipos cercanos al punto de acceso. La capacidad disponible "
                       "a esta distancia se comparte entre los usuarios.")
    else:
        motivos.append("Las antenas direccionales concentran la señal hacia el otro extremo, lo que permite "
                       "comunicar los dos sitios por radio a esta distancia.")
    if ficha["tipo"] == "guiado":
        motivos.append(f"El sitio permite tender cable y el recorrido está dentro del alcance de "
                       f"**{fmt_dist(ficha['distancia_max_m'])}** de esta configuración.")
        if condiciones["alta_emi"] and ficha["vulnerabilidad_emi"] == "nula":
            motivos.append("La fibra lleva los datos mediante luz. Los campos electromagnéticos del sitio "
                           "no inducen ruido eléctrico en la señal óptica.")
    else:
        if not condiciones["se_puede_cablear"]:
            motivos.append("La señal viaja por el aire, de modo que conecta los extremos aunque el terreno impida tender cable.")
        if medio["id"] != "wifi6" and condiciones["linea_de_vista"]:
            motivos.append("La línea de vista despejada permite orientar las antenas directamente una hacia la otra.")
    return motivos


# ------------------------------------------------------------------- dashboard
st.title("Simulador y recomendador de enlaces de telecomunicaciones")
with st.container():
    st.container(key="intro_simulador").markdown("Compara cables y enlaces inalámbricos según la distancia, el tráfico esperado y las condiciones del lugar.")

    resumen = st.container(key="resumen")
    db = r["desglose_ancho_banda"]
    formula_bw = ayuda(
        f"Tráfico base: **{db['suma_base_mbps']:g} Mbps**, sumando cantidad × consumo de cada dispositivo.",
        f"Simultaneidad supuesta: **{db['factor_simultaneidad']:.0%}** del tráfico base.",
        f"Margen técnico supuesto: **{(db['margen_tecnico'] - 1):.0%}** adicional.",
        f"{db['suma_base_mbps']:g} Mbps × {db['factor_simultaneidad']} × {db['margen_tecnico']} ≈ **{bw:g} Mbps**.",
    )
    resumen.metric("Ancho de banda requerido", fmt_mbps(bw), help=formula_bw)
    resumen.metric("Medios viables", len(viables), help=ayuda(f"**{len(viables)} de {len(motor.MEDIOS)}** cumplen los filtros.", "Se revisan capacidad, alcance y condiciones del sitio."))
    resumen.metric("Medios descartados", len(descartados), help=ayuda(f"**{len(descartados)} de {len(motor.MEDIOS)}** incumplen algún filtro.", "Cada alternativa se cuenta una sola vez."))
    rec = next((v for v in viables if v["id"] == r["recomendado"]), None)
    motivos = motivos_recomendacion(rec, entrada["condiciones"], d, bw) if rec else []
    with resumen.container(key="medio_recomendado"):
        st.markdown("Recomendado", help=ayuda(*motivos) if rec else "Consulta los motivos de descarte para este escenario.")
        st.markdown(f"**{rec['medio'] if rec else 'Ninguno'}**")
    if bw == 0:
        st.info("Agrega al menos un dispositivo para comparar alternativas con una demanda de tráfico.")
        st.stop()

    if not viables:
        st.error("Ningún medio cumple los requisitos de este escenario. "
                 "Revisa abajo por qué se descartó cada uno y qué condición podrías relajar.")

    # ----------------------------------------------------------------- ranking
    if viables:
        st.header("Ranking de medios viables")
        st.markdown("<div style='height: 1.5rem'></div>", unsafe_allow_html=True)
        exportacion = pd.DataFrame([
            {"Posición": i + 1, "Medio": v["medio"], "Tipo de medio": TIPOS_DE_MEDIO[v["id"]],
             "Puntaje (0-100)": v["puntaje"], "Costo estimado de materiales (MXN)": v["costo_mxn"],
             "Capacidad (Mbps)": v["capacidad_mbps"], "Demanda requerida (Mbps)": bw,
             "Margen disponible (Mbps)": v["margen_mbps"], "Distancia (m)": d,
             "Peso de costo": r["pesos_usados"]["costo"],
             "Peso de margen": r["pesos_usados"]["margen"],
             "Peso de fiabilidad": r["pesos_usados"]["fiabilidad"]}
            for i, v in enumerate(viables)
        ])
        st.download_button("Descargar ranking (.csv)",
                           exportacion.to_csv(index=False).encode("utf-8-sig"),
                           file_name="ranking_medios.csv", mime="text/csv", key="exportar_ranking",
                           help="Incluye los medios viables en orden, sus costos aproximados en MXN, capacidad, demanda y pesos del escenario actual.")
        def desglose_medio(i, v):
            """Contenido del desglose; se muestra dentro de la ventana emergente."""
            ficha = motor.MEDIOS[v["id"]]
            costo = ficha["costo"]
            pesos = r["pesos_usados"]
            st.markdown(EXPLICACIONES[ficha["id"]])
            if i == 0:
                st.markdown(ayuda(*motivos))
            else:
                st.markdown(f"**En este escenario**, a **{fmt_dist(d)}** ofrece "
                            f"**{fmt_mbps(v['capacidad_mbps'])}** frente a una demanda de **{fmt_mbps(bw)}**. "
                            f"Quedan **{fmt_mbps(v['margen_mbps'])}** disponibles.")
            a = st.container()
            cd = v["costo_desglose"]
            a.markdown("**Costo aproximado (MXN)**")
            a.markdown(f"- Equipo presupuestado: {mxn(cd['equipo_mxn'])}\n"
                       f"- Cable ({fmt_dist(d)}): {mxn(cd['cable_mxn'])}\n"
                       f"- **Total: {mxn(v['costo_mxn'])}**")
            fuentes = motor._D["fuentes"]
            ids = dict.fromkeys(ficha["fuentes_costo"] + ficha["fuentes_velocidad"] + ficha["atenuacion"]["fuentes"])
            a.caption(costo["nota"].replace("$", r"\$"))
            instalacion = a.number_input(
                "Cotización adicional de instalación (MXN)", min_value=0.0, value=None,
                key=f"instalacion_{v['id']}_{d}", placeholder="Sin cotización",
                help=ayuda("Introduce el importe adicional cotizado para **este enlace y distancia**.",
                           "El ranking compara materiales; este importe sirve para calcular tu presupuesto instalado."),
            )
            if instalacion is not None:
                a.markdown(f"Materiales + instalación: **{mxn(v['costo_mxn'] + instalacion)} MXN**")

            a.markdown("Fuentes: " + " · ".join(f"[{k}]({fuentes[k]['url']})" for k in ids))
            if v["atenuacion_total_db"] is not None:
                a.markdown(f"**Atenuación total:** {v['atenuacion_total_db']} dB")
            if v["fspl_db"] is not None:
                a.markdown(f"**Pérdida en espacio libre (FSPL):** {v['fspl_db']} dB")
                det = v["detalle_enlace"]
                if det.get("mcs"):
                    a.markdown(f"**Modulación elegida:** {det['mcs']} · "
                               f"Prx {det['prx_dbm']} dBm")
            b = st.container()
            b.markdown("**Subpuntajes (0-100)**")
            for k, nombre in (("costo", "Costo"), ("margen", "Margen de ancho de banda"),
                              ("fiabilidad", "Resistencia a EMI")):
                b.progress(v["subpuntajes"][k] / 100,
                           text=f"{nombre}: {v['subpuntajes'][k]} (peso {r['pesos_usados'][k]:.0%})")
            if v["confianza_datos"] != "alta":
                st.warning(f"Confianza de los datos: **{v['confianza_datos']}**. "
                           + ("; ".join(v["por_verificar"]) if v["por_verificar"] else ""))

        def abrir_desglose(i, v):
            @st.dialog(f"{i + 1}. {v['medio']}", width="large")
            def _dialogo():
                with st.container(key="detalle_ranking"):
                    desglose_medio(i, v)
            _dialogo()

        tarjetas = st.container(key="tarjetas_ranking")
        for i, v in enumerate(viables):
            with tarjetas.container(key=f"medio_fila_{i}"):
                st.markdown(f"### {i + 1}. {v['medio']}")
                ficha = motor.MEDIOS[v["id"]]
                st.caption(TIPOS_DE_MEDIO[ficha["id"]],
                           help=EXPLICACIONES[ficha["id"]])
                costo = ficha["costo"]
                detalle = v["detalle_enlace"]
                pesos = r["pesos_usados"]
                sub = v["subpuntajes"]
                ayuda_puntaje = ayuda(
                    f"Costo: **{sub['costo']:g}/100** × **{pesos['costo']:.2%}**. Se compara con el menor costo viable.",
                    f"Margen: **{sub['margen']:g}/100** × **{pesos['margen']:.2%}**. Es el margen disponible como porcentaje de la demanda, limitado a 100 y con denominador mínimo de 1 Mbps.",
                    f"Resistencia a EMI: **{sub['fiabilidad']:g}/100** × **{pesos['fiabilidad']:.2%}** según la vulnerabilidad {ficha['vulnerabilidad_emi']} y las condiciones del sitio.",
                    f"Suma ponderada: **{v['puntaje']:.1f}/100**.",
                )
                ayuda_costo = ayuda(
                    f"Equipo presupuestado: **{mxn(costo['equipo_mxn'])} MXN**.",
                    f"Cable: **{d:g} m** × **{costo['por_metro_mxn']:.2f} MXN/m**.",
                    f"Total de materiales: **{mxn(v['costo_mxn'])} MXN**.",
                    "Consulta las inclusiones y exclusiones en el detalle del enlace.",
                )
                if ficha["tipo"] == "guiado":
                    tramo = next(t for t in ficha["velocidad_por_distancia"] if d <= t["hasta_m"])
                    ayuda_cap = ayuda(f"Distancia seleccionada: **{d:g} m**.",
                                      f"Tramo de la tabla: hasta **{tramo['hasta_m']:g} m**.",
                                      f"Capacidad de la configuración: **{v['capacidad_mbps']:g} Mbps**.")
                elif "agregada_mbps" in detalle:
                    ayuda_cap = ayuda(f"Modo **{detalle['mcs']}**, con **{detalle['prx_dbm']} dBm** de potencia recibida.",
                                      f"Reserva de desvanecimiento: **{ficha['margen_desvanecimiento_db']} dB**.",
                                      f"**{detalle['agregada_mbps']:g} Mbps** agregados ÷ 2 sentidos = **{v['capacidad_mbps']:g} Mbps**.")
                elif "mcs" in detalle and "fraccion_sentido" in ficha:
                    ayuda_cap = ayuda(f"Modo **{detalle['mcs']}** a **{detalle['prx_dbm']} dBm**.",
                                      f"Reserva de desvanecimiento: **{ficha['margen_desvanecimiento_db']} dB**.",
                                      f"Base por sentido: **{ficha['velocidad_nominal_mbps']} Mbps** × **{ficha['fraccion_sentido']:.0%}** del tiempo de transmisión.",
                                      f"Al ajustar por la eficiencia relativa del modo, se estiman **{v['capacidad_mbps']:g} Mbps**.")
                elif ficha["id"] == "wifi6" and (prueba := ficha.get("prueba_transferencia")):
                    ayuda_cap = ayuda(f"Referencia EAP650: **{ficha['velocidad_real_estimada_mbps']} Mbps** con un cliente a **{ficha['distancia_max_m']} m**.",
                                      f"Prueba: **{prueba['megabytes_s']} MB/s × 8 bits/byte** en un canal de **{prueba['canal_mhz']} MHz**.",
                                      "La capacidad disponible se comparte entre clientes y depende del entorno.")
                else:
                    ayuda_cap = ayuda(f"Distancia evaluada: **{d:g} m**.",
                                      f"Capacidad estimada por el motor: **{v['capacidad_mbps']:g} Mbps**.")
                cifras = st.container(key=f"cifras_medio_{i}")
                cifras.metric("Puntaje", f"{v['puntaje']:.1f}", help=ayuda_puntaje)
                cifras.metric("Materiales (MXN)", mxn(v["costo_mxn"]), help=ayuda_costo)
                cifras.metric("Capacidad", fmt_mbps(v["capacidad_mbps"]), help=ayuda_cap)
                cifras.metric("Margen AB", fmt_mbps(v["margen_mbps"]),
                          help=ayuda(f"Capacidad: **{v['capacidad_mbps']:g} Mbps**.", f"Demanda: **{bw:g} Mbps**.", f"Capacidad − demanda ≈ **{v['margen_mbps']:g} Mbps** disponibles."))
                if st.button("Ver desglose", key=f"abrir_{i}", width="stretch"):
                    abrir_desglose(i, v)

        # ------------------------------------------------------------- gráficas
        st.header("Gráficas")
        st.markdown("<div style='height: 1.5rem'></div>", unsafe_allow_html=True)
        g1, g2 = st.columns(2)

        with g1.container(key="grafica_costo"):
            st.subheader("Costo de materiales vs. capacidad")
            df = pd.DataFrame([{"Medio": v["medio"], "Costo (MXN)": v["costo_mxn"],
                                "Capacidad (Mbps)": v["capacidad_mbps"], "Puntaje": v["puntaje"],
                                "Tipo": "Guiado" if v["tipo"] == "guiado" else "No guiado"}
                               for v in viables])
            log_y = st.toggle("Escala logarítmica en capacidad", value=True, key="log_y")
            fig = px.scatter(df, x="Costo (MXN)", y="Capacidad (Mbps)", color="Tipo", custom_data=["Medio", "Puntaje"],
                             size="Puntaje", size_max=28, log_y=log_y,
                             color_discrete_map={"Guiado": "#648edb", "No guiado": "#9ab713"},
                             )
            fig.update_traces(hovertemplate=(
                "<b>%{customdata[0]}</b><br>• Materiales: <b>%{x:,.2f} MXN</b>"
                "<br>• Capacidad: <b>%{y:g} Mbps</b><br>• Puntaje: <b>%{customdata[1]:.1f}/100</b><extra></extra>"))
            fig.add_hline(y=bw, line_dash="dash", line_color="red",
                          annotation_text=f"Requerido: {bw} Mbps", annotation_position="bottom right")
            fig.update_layout(margin=dict(t=10, b=10), legend_title_text="")
            mostrar_grafica(fig, 310)
            st.caption("Cada punto representa un medio. Más a la derecha cuesta más. Más arriba puede transportar más datos por segundo. Pasa el cursor por un punto para ver su nombre.")
            with st.expander("Ver nombres y valores de todos los puntos"):
                st.dataframe(df[["Medio", "Tipo", "Costo (MXN)", "Capacidad (Mbps)", "Puntaje"]],
                             hide_index=True, width="stretch")

        with g2.container(key="grafica_curva"):
            st.subheader("Curva de atenuación", help=ayuda("Cable: **dB/km × km** a la frecuencia indicada.", "Radio: **32.44 + 20 log₁₀(km) + 20 log₁₀(MHz)**.", "En interiores la curva representa espacio libre."))
            opciones = {v["id"]: v["medio"] for v in viables}
            elegido = st.selectbox("Medio a graficar", list(opciones), format_func=opciones.get,
                                   index=0, key="medio_curva")
            curva = motor.curva_atenuacion(elegido, d)
            fig2 = go.Figure(go.Scatter(x=curva["x_m"], y=curva["y_db"], mode="lines",
                                        name=opciones[elegido], line=dict(color="#648edb", width=3)))
            fig2.add_trace(go.Scatter(x=[curva["x_m"][-1]], y=[curva["y_db"][-1]], mode="markers+text",
                                      text=[f"{curva['y_db'][-1]:.1f} dB"], textposition="top left",
                                      marker=dict(size=10), showlegend=False))
            fig2.update_traces(hovertemplate="• Distancia: <b>%{x:,.1f} m</b><br>• Pérdida: <b>%{y:.2f} dB</b><extra></extra>")
            fig2.update_layout(xaxis_title="Distancia (m)", yaxis_title="Pérdida (dB)",
                               margin=dict(t=10, b=10), showlegend=False)
            mostrar_grafica(fig2, 310)
            medio_curva = motor.MEDIOS[elegido]
            km = d / 1000
            perdida = curva["y_db"][-1]
            if curva["tipo"] == "atenuacion_cable":
                formula = ayuda(f"Coeficiente: **{medio_curva['atenuacion']['db_por_km']:g} dB/km**.",
                                f"Distancia: **{km:g} km**.",
                                f"Pérdida de cable: **{perdida:g} dB**, excluyendo conectores y empalmes.")
            else:
                formula = ayuda(f"Distancia: **{km:g} km** a **{medio_curva['frecuencia_mhz']:g} MHz**.",
                                f"32.44 + 20 log₁₀({km:g}) + 20 log₁₀({medio_curva['frecuencia_mhz']:g}) ≈ **{perdida:g} dB**.",
                                "El cálculo supone espacio libre y excluye obstáculos y lluvia.")
            texto_perdida = ("El cable debilita la señal a medida que aumenta su longitud."
                             if curva["tipo"] == "atenuacion_cable" else
                             "La señal de radio llega más débil cuanto más se separan las antenas. Esta curva supone un trayecto sin obstáculos.")
            st.caption(f"{texto_perdida} A {fmt_dist(d)}, la pérdida estimada es de {perdida:.2f} dB.", help=ayuda(curva["etiqueta"]) + "\n" + formula)

        with st.container(key="grafica_puntaje"):
            st.subheader(f"¿Por qué se recomienda {rec['medio']}?")
            st.markdown(ayuda(*motivos))

    # -------------------------------------------------------------- descartados
    st.header("Medios descartados")
    with st.expander(f"Ver por qué se descartaron {len(descartados)} medios", expanded=not viables):
        if not descartados:
            st.success("Ningún medio fue descartado.")
        for x in descartados:
            ficha = motor.MEDIOS[x["id"]]
            tipo = "Guiado" if ficha["tipo"] == "guiado" else "No guiado"
            st.markdown(f"**{x['medio']}** ({tipo}) — ❌ {x['motivo']}")
            st.caption("Cómo funciona", help=EXPLICACIONES[ficha["id"]])
            if len(x["motivos"]) > 1:
                st.caption("Otros motivos: " + "; ".join(x["motivos"][1:]))

    st.divider()
    st.caption(f"Los precios están en pesos mexicanos. El catálogo se creó el {META['fecha_consulta']} "
               f"y su última actualización fue el {META.get('fecha_actualizacion', META['fecha_consulta'])}. "
               "Confirma el precio con la tienda antes de comprar. Puedes consultar las fuentes en el detalle de cada medio.")
