import random

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

import motor


def bits_de_entrada(valor, modo):
    if modo == "Texto":
        return "".join(f"{byte:08b}" for byte in valor.encode("utf-8"))
    bits = "".join(valor.split())
    if set(bits) - {"0", "1"}:
        raise ValueError("El patrón admite ceros, unos y espacios.")
    return bits


def simular(bits, perdida_db, snr_referencia, penalizacion):
    tx = np.repeat([1.0 if bit == "1" else -1.0 for bit in bits], 16)
    ganancia = 10 ** (-perdida_db / 20)
    ruido_rms = 10 ** ((penalizacion - snr_referencia) / 20)
    ruido = np.random.default_rng(42).normal(0, ruido_rms, len(tx))
    rx = tx * ganancia + ruido
    recibidos = "".join("1" if muestra >= 0 else "0" for muestra in rx[8::16])
    return tx, rx, recibidos


def mostrar_laboratorio(distancia, alta_emi, resultado, escenarios):
    with st.expander("Unidades y términos para empezar"):
        st.markdown("- **Mbps** significa millones de bits por segundo. **1000 Mbps = 1 Gbps**. Una capacidad mayor permite transportar más información por segundo.\n"
                    "- **m y km** indican la longitud del enlace. **1000 m = 1 km**.\n"
                    "- **dB** expresa una relación. Más pérdida en dB deja una señal más débil. Más SNR en dB permite distinguirla mejor del ruido.\n"
                    "- **dBm** expresa potencia respecto a 1 milivatio. Una recepción de **−60 dBm** es más fuerte que una de **−80 dBm**.\n"
                    "- **dBi** expresa cuánto concentra una antena la señal en una dirección respecto a una referencia ideal.\n"
                    "- **µs** significa microsegundo. **1 000 000 µs = 1 segundo**.\n"
                    "- **Guiado** significa que la señal sigue un cable. **No guiado** significa que viaja por el aire.\n"
                    "- Los valores de este laboratorio proceden del catálogo o de supuestos ajustables. Las explicaciones de cada experimento indican qué representa el modelo.")

    senal, capacidad, retardo, radio, crecimiento, reto = st.tabs(["Simulador de señal", "Capacidad contra distancia", "Retardo y paquete", "Enlace inalámbrico", "Qué pasa si…", "Modo reto"])
    with reto:
        mostrar_reto(escenarios)
    with crecimiento:
        mostrar_crecimiento(resultado)
    with radio:
        mostrar_radio(distancia)
    with retardo:
        mostrar_retardo(distancia)
    with capacidad:
        mostrar_capacidad(distancia)
    with senal:
        mostrar_senal(distancia, alta_emi)


def tramos_capacidad(medio_id):
    # Los perfiles del catálogo son escalones de capacidad decreciente.
    inicio, fin = 10, 20000
    while inicio <= fin:
        tasa = motor.capacidad_a_distancia(medio_id, inicio)
        if tasa is None:
            break
        bajo, alto = inicio, fin
        while bajo < alto:
            mitad = (bajo + alto + 1) // 2
            if motor.capacidad_a_distancia(medio_id, mitad) == tasa:
                bajo = mitad
            else:
                alto = mitad - 1
        yield inicio, bajo, tasa
        inicio = bajo + 1


def mostrar_capacidad(distancia):
    st.subheader("Capacidad contra distancia")
    st.write('Compara cuánta información puede transportar cada medio según la longitud del enlace.')
    with st.expander("Cómo usar esta sección", expanded=True):
        st.markdown('1. Selecciona los medios que quieres comparar. Para empezar, deja solo **Cat 6 y Cat 6A**.\n2. Mueve la distancia del panel y busca la **línea vertical punteada**. Abre la tabla inferior para leer los valores en ese punto.\n3. Pasa el cursor sobre una curva para ver distancia y capacidad. Pulsa un nombre de la leyenda para ocultar o mostrar su curva.')
    seleccion = st.multiselect("Medios a comparar", list(motor.MEDIOS), default=list(motor.MEDIOS),
                               format_func=lambda k: motor.MEDIOS[k]["nombre"], key="lab_comparar")
    if not seleccion:
        st.info("Selecciona al menos un medio para dibujar su curva.")
        return
    fig = go.Figure()
    filas = []
    for medio_id in seleccion:
        nombre = motor.MEDIOS[medio_id]["nombre"]
        x, y = [], []
        for inicio, fin, tasa in tramos_capacidad(medio_id):
            x.extend([inicio, fin])
            y.extend([tasa, tasa])
        fig.add_trace(go.Scatter(x=x, y=y, name=nombre, mode="lines+markers",
                                 marker=dict(size=4), line=dict(shape="hv", simplify=False),
                                 hovertemplate="<b>%{fullData.name}</b><br>%{x:,} m · %{y:,} Mbps<extra></extra>"))
        actual = motor.capacidad_a_distancia(medio_id, distancia)
        filas.append({"Medio": nombre, "Capacidad en el punto seleccionado":
                      "Sin medición" if actual is None else f"{actual:,g} Mbps"})
    fig.add_vline(x=distancia, line_dash="dot", line_color="#556170")
    fig.update_xaxes(type="log", title="Distancia del enlace (m, escala logarítmica)",
                     tickvals=[10, 30, 55, 100, 300, 1000, 3000, 10000, 20000])
    fig.update_yaxes(title="Capacidad (Mbps)", rangemode="tozero")
    fig.update_layout(height=450, margin=dict(t=12, l=10, r=10, b=8),
                      legend=dict(orientation="h", y=-0.22))
    st.plotly_chart(fig, width="stretch", key="lab_grafica_capacidad")
    st.caption(f"La línea punteada marca los {distancia:,} m del panel. Cada escalón representa la capacidad del equipo a esa distancia, antes de aplicar los filtros del sitio. "
               "En Wi-Fi la referencia termina a 10 m: más allá falta una medición.")
    st.markdown("- El eje horizontal indica **distancia**. Usa una escala logarítmica para mostrar enlaces cortos y largos juntos; la separación visual entre marcas no representa siempre la misma cantidad de metros.\n"
                "- El eje vertical indica **capacidad en Mbps**. Cada bajada muestra un cambio de capacidad en el catálogo.\n"
                "- **0 Mbps** indica que el modelo supera el alcance admitido. **Sin medición** indica que faltan datos para asignar una capacidad.\n"
                "- Prueba Cat 6 a **55, 56, 100 y 101 m** para observar sus cambios de capacidad. La viabilidad final también depende de las condiciones del sitio.")
    with st.expander(f"Comparar los valores a {distancia:,} m"):
        st.dataframe(filas, hide_index=True, width="stretch")


def mostrar_senal(distancia, alta_emi):
    st.subheader("Simulador de señal")
    st.write('Observa cómo un mensaje pierde fuerza y puede confundirse con el ruido al recorrer un cable o viajar por el aire.')
    with st.expander("Cómo usar esta sección", expanded=True):
        st.markdown('1. Elige un medio y escribe texto o una secuencia de **0 y 1**. Un bit es una de esas dos cifras; el texto se convierte en bits automáticamente.\n2. Cambia la **distancia** en el panel de control. Aquí también se toma la casilla de **alta interferencia electromagnética (EMI)**, que representa ruido de fuentes como maquinaria.\n3. Ajusta la **SNR**, la relación entre la fuerza de la señal y el ruido. Una cifra mayor facilita distinguir los bits. Prueba bajarla poco a poco y observa los errores.')
    st.caption("Escribe un mensaje y cambia la distancia en el panel de control para observar qué bits logra recuperar el receptor.")
    col_medio, col_modo = st.columns([2, 1])
    medio = col_medio.selectbox("Medio de transmisión", list(motor.MEDIOS),
                                format_func=lambda k: motor.MEDIOS[k]["nombre"], key="lab_medio")
    modo = col_modo.radio("Entrada", ["Patrón de bits", "Texto"], horizontal=True, key="lab_modo")
    if modo == "Texto":
        valor = st.text_input("Texto para transmitir (UTF-8)", "Hola", max_chars=128, key="lab_texto")
    else:
        valor = st.text_input("Patrón de bits", "10110010", max_chars=1024, key="lab_bits")
    try:
        bits = bits_de_entrada(valor, modo)
    except ValueError as err:
        st.warning(str(err))
        return
    if not bits:
        st.info("Escribe al menos un bit o un carácter para transmitir.")
        return

    ficha = motor.MEDIOS[medio]
    cable = ficha["tipo"] == "guiado"
    perdida = (motor.atenuacion_total_db(medio, distancia) if cable
               else motor.fspl_db(distancia / 1000, ficha["frecuencia_mhz"]))
    snr = st.slider("SNR de referencia antes de la pérdida (dB)", 0, 170,
                    value=30 if cable else 120, key="lab_snr_cable" if cable else "lab_snr_radio",
                    help="- **SNR** compara señal y ruido.\n- Con **0 dB** tienen la misma potencia media; una SNR negativa indica más ruido que señal.\n- Este control fija la referencia previa a la pérdida; el indicador del receptor muestra la restante.")
    penalizacion = {"alta": 10, "media": 6, "baja": 3, "nula": 0}[ficha["vulnerabilidad_emi"]] if alta_emi else 0
    tx, rx, recibidos = simular(bits, perdida, snr, penalizacion)
    errores = [i for i, (a, b) in enumerate(zip(bits, recibidos)) if a != b]
    a, b, c, e = st.columns(4)
    a.metric("Pérdida del medio", f"{perdida:.2f} dB", help=f"Distancia del panel: **{distancia:,} m**. La amplitud se multiplica por 10^(−pérdida/20).")
    b.metric("SNR en el receptor", f"{snr - perdida - penalizacion:.2f} dB",
             help=f"- Referencia inicial **{snr} dB**.\n- Se restan pérdida **{perdida:.2f} dB** y penalización por interferencia **{penalizacion} dB**.\n- Cuanto mayor sea el resultado, más sobresale la señal del ruido en este modelo.")
    c.metric("Bits erróneos", f"{len(errores)} / {len(bits)}")
    e.metric("BER observada", f"{len(errores) / len(bits):.2%}", help="Bits erróneos divididos entre todos los bits enviados.")

    visibles = min(32, len(bits))
    indices = np.arange(16 * visibles)
    x = indices / 16
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=.13,
                        subplot_titles=("Transmisor", "Receptor"))
    fig.add_trace(go.Scatter(x=x, y=tx[indices], mode="lines", line=dict(shape="hv", color="#526da2")), row=1, col=1)
    fig.add_trace(go.Scatter(x=x, y=rx[indices], mode="lines", line=dict(color="#526da2")), row=2, col=1)
    fig.add_hline(y=0, line_dash="dot", row=2, col=1)
    fallos = np.array([i * 16 + 8 for i in errores if i < visibles], dtype=int)
    if fallos.size:
        fig.add_trace(go.Scatter(x=x[fallos], y=rx[fallos], mode="markers",
                                 marker=dict(color="#b42318", size=9, symbol="x")), row=2, col=1)
    fig.update_yaxes(title_text="Amplitud relativa")
    fig.update_xaxes(title_text="Tiempo en intervalos de bit", row=2, col=1)
    fig.update_layout(height=400, margin=dict(t=36, b=10, l=10, r=10), showlegend=False)
    st.plotly_chart(fig, width="stretch", key="lab_ondas")
    st.markdown("- **Arriba** se ve la señal enviada. **Abajo**, la señal debilitada y mezclada con ruido.\n"
                "- El receptor decide **1** si la muestra queda sobre cero y **0** si queda debajo. Las cruces rojas indican decisiones equivocadas.\n"
                "- **BER** es la proporción de bits erróneos. Por ejemplo, **2 errores de 100 bits = 2 %**. El indicador cuenta todo el mensaje, aunque la gráfica muestra hasta 32 bits.\n"
                "- Los dos paneles ajustan su escala vertical. Compara sus números de amplitud para apreciar la pérdida de fuerza.")
    st.info(f"En este envío se recuperaron correctamente **{len(bits)-len(errores)} de {len(bits)} bits**. "
            "La BER observada describe este mensaje y estos ajustes; una muestra sin errores puede cambiar con otro mensaje o nivel de ruido.")
    st.caption(f"Se muestran los primeros {visibles} de {len(bits)} bits. Cada panel ajusta su escala vertical. "
               "Las cruces rojas marcan decisiones incorrectas en el centro de un bit.")
    st.code(f"Enviados   {bits[:visibles]}\nRecibidos  {recibidos[:visibles]}", language=None)
    with st.expander("Cómo interpretar el experimento"):
        st.write("El 1 se representa con +1 y el 0 con −1. El receptor toma una muestra en el centro de cada bit y decide por su signo. "
                 "Usamos el mismo patrón de ruido gaussiano al mover la distancia para que puedas comparar los resultados.")
        st.write("Al activar alta EMI, el modelo aumenta el ruido según la vulnerabilidad del medio. "
                 "Las penalizaciones de 0, 3, 6 y 10 dB son supuestos didácticos. "
                 "Para radio se usa pérdida en espacio libre. La simulación omite antenas, ecualización y corrección de errores.")
        st.write("El límite de alcance del catálogo y los errores de este mensaje son dos cosas distintas. "
                 "Un Cat 6 a 120 m excede el alcance modelado aunque esta muestra llegue sin errores.")



def mostrar_retardo(distancia):
    st.subheader("Retardo y paquete")
    st.write('Un paquete es un grupo de bits que se envían juntos. Este experimento muestra cuándo empieza y cuándo termina de llegar.')
    with st.expander("Cómo usar esta sección", expanded=True):
        st.markdown('1. Elige un medio y una distancia en el panel. Empieza con un paquete de **1500 bytes**; cada byte contiene **8 bits**.\n2. Conserva al principio la velocidad propuesta. **0.67 c** significa el **67 % de la velocidad de la luz**. Puedes ajustarla si conoces la del cable.\n3. Pulsa **Reproducir**. Después duplica el tamaño del paquete y compara los tiempos. Alargar el enlace aumenta la propagación; aumentar los bytes aumenta la transmisión.')
    medio = st.selectbox("Medio del enlace", list(motor.MEDIOS),
                         format_func=lambda k: motor.MEDIOS[k]["nombre"], key="retardo_medio")
    ficha = motor.MEDIOS[medio]
    a, b = st.columns(2)
    tamano = a.number_input("Tamaño del paquete (bytes)", 1, 65535, 1500, key="retardo_bytes", help='Cantidad de información del paquete. Cada byte contiene 8 bits. Un paquete mayor tarda más en colocarse por completo en el enlace.')
    factor = b.number_input("Velocidad como fracción de c", .10, 1.0,
                            float(ficha["propagacion"]["fraccion_c"]), .01, format="%.4f", key=f"vel_{medio}")
    st.caption("c = 299 792 458 m/s. " + ficha["propagacion"]["nota"])
    for fuente_id in ficha["propagacion"].get("fuentes", []):
        fuente = motor._D["fuentes"][fuente_id]
        st.markdown(f"[{fuente['descripcion']}]({fuente['url']})")
    velocidad = factor * 299792458
    propagacion = distancia / velocidad
    tasa = motor.capacidad_a_distancia(medio, distancia)
    st.metric("Propagación en un sentido", f"{propagacion * 1e6:.3f} µs",
              help=f"- **{distancia:,} m** divididos entre **{velocidad:,.0f} m/s**.\n- Tiempo que tarda el primer bit en llegar.")
    if tasa is None or tasa <= 0:
        st.info("El catálogo carece de capacidad utilizable a esta distancia. Cambia el medio o reduce la distancia para animar el paquete.")
        return
    st.caption(f"Capacidad usada para transmitir el paquete a esta distancia · {tasa:,.1f} Mbps. Un microsegundo (µs) equivale a una millonésima de segundo.")
    transmision = tamano * 8 / (tasa * 1e6)
    total = propagacion + transmision
    a, b = st.columns(2)
    a.metric("Transmisión", f"{transmision * 1e6:.3f} µs",
             help=f"- **{tamano * 8:,} bits** divididos entre **{tasa:,g} millones de bits/s**.\n- Tiempo para colocar todo el paquete en el medio.")
    b.metric("Llegada del último bit", f"{total * 1e6:.3f} µs",
             help="- Suma de propagación y transmisión.\n- Modelo de un enlace sin colas, procesamiento ni retransmisiones.")
    def segmento(t):
        return go.Scatter(x=[min(distancia, max(0, velocidad*(t-transmision))), min(distancia, velocidad*t)],
                          y=[0, 0], mode="lines", line=dict(color="#b9d900", width=16), hoverinfo="skip")
    tiempos = sorted(set(np.linspace(0, total, 61).tolist()+[propagacion, transmision]))
    fig = go.Figure(data=[segmento(0)], frames=[go.Frame(name=str(i), data=[segmento(t)],
                    layout=dict(title_text=f"Tiempo simulado · {t*1e6:.3f} µs")) for i,t in enumerate(tiempos)])
    fig.update_layout(height=240, title="Tiempo simulado · 0 µs", showlegend=False,
                      xaxis=dict(range=[-distancia*.03, distancia*1.03], title="Posición sobre el enlace (m)",
                                 tickvals=[0, distancia], ticktext=["Transmisor", f"Receptor · {distancia:,} m"]),
                      yaxis=dict(visible=False, range=[-1,1]), margin=dict(t=45,b=70),
                      updatemenus=[dict(type="buttons", y=-.4, buttons=[dict(label="Reproducir", method="animate",
                          args=[None, dict(frame=dict(duration=70, redraw=False), transition=dict(duration=0), fromcurrent=False)])])])
    st.plotly_chart(fig, width="stretch", key="retardo_animacion")
    st.caption("El segmento verde muestra los bits que ocupan el enlace. Su frente es el primer bit y su cola el último. La animación amplía el tiempo para hacerlo visible.")
    with st.expander("Cómo interpretar los tiempos"):
        st.markdown("- **Propagación = distancia / velocidad**. Crece al alargar el enlace.\n"
                    "- **Transmisión = bits / tasa**. Crece con el tamaño del paquete y disminuye al aumentar la tasa.\n"
                    "- El receptor empieza a recibir tras la propagación y termina tras la suma de ambos tiempos.\n"
                    "- Se usa la capacidad del catálogo a la distancia seleccionada. El tráfico real puede reducir la tasa disponible.")



def mostrar_radio(distancia):
    st.subheader("Presupuesto de enlace y zona de Fresnel")
    st.write('Calcula cuánta potencia llega al receptor y observa cuánto espacio conviene dejar libre alrededor de la trayectoria de radio.')
    with st.expander("Cómo usar esta sección", expanded=True):
        st.markdown('1. Elige la distancia en el panel. Ajusta frecuencia, potencia y antenas con los datos de un equipo, o conserva los valores iniciales para explorar.\n2. Revisa la **potencia recibida**, el **margen sobre sensibilidad** y la **reserva**. Baja la potencia para ver cuándo deja de cubrirse la reserva.\n3. Sube el obstáculo o baja las antenas y observa el dibujo. Una línea directa despejada también necesita espacio libre alrededor, llamado **zona de Fresnel**.\n4. Prueba aumentar las pérdidas por lluvia. Este control indica **dB perdidos por kilómetro**; por ejemplo, **2 dB/km** en **5 km** restan **10 dB**.')
    st.caption(f"Distancia del panel · {distancia:,} m. Ajustes independientes para explorar un enlace de radio.")
    a, b, c = st.columns(3)
    frecuencia = a.slider("Frecuencia (GHz)", 1.0, 60.0, 5.0, .1, key="rf_f", help='Frecuencia de la onda de radio. 1 GHz equivale a mil millones de ciclos por segundo. Al cambiarla se recalculan la pérdida en espacio libre y el tamaño de Fresnel.')
    potencia = b.slider("Potencia transmitida (dBm)", -10, 40, 20, key="rf_p", help='Potencia que entrega el transmisor antes de la antena. Un valor mayor aumenta la potencia recibida en este modelo. Usa el valor de la ficha de tu equipo para un caso concreto.')
    sensibilidad = c.slider("Sensibilidad del receptor (dBm)", -110, -30, -75, key="rf_s", help='Potencia mínima que necesita el receptor para una tasa y modulación determinadas. Por ejemplo, −80 dBm permite recibir señales más débiles que −70 dBm.')
    a, b, c = st.columns(3)
    gt = a.slider("Ganancia transmisora (dBi)", 0, 45, 23, key="rf_gt", help='Concentración de la antena transmisora hacia el receptor. Una ganancia mayor suele exigir apuntar con más precisión.')
    gr = b.slider("Ganancia receptora (dBi)", 0, 45, 23, key="rf_gr", help='Capacidad de la antena receptora para captar señal de la dirección elegida. En el cálculo se suma a la ganancia transmisora.')
    reserva = c.slider("Reserva para desvanecimiento (dB)", 0, 40, 15, key="rf_reserva", help='Margen que quieres guardar ante bajadas temporales de señal, por ejemplo por cambios de propagación. Se resta del margen disponible para comprobar si alcanza.')
    a, b = st.columns(2)
    otras = a.slider("Otras pérdidas combinadas (dB)", 0.0, 30.0, 2.0, .5, key="rf_otras", help='Suma de pérdidas que deseas representar por cables, conectores u otros efectos. Introduce la pérdida total de ambos extremos.')
    lluvia = b.slider("Atenuación específica por lluvia (dB/km)", 0.0, 20.0, 0.0, .1, key="rf_lluvia",
                       help="Supuesto ajustable para lluvia uniforme en todo el trayecto. Depende de frecuencia, polarización e intensidad. Consulta ITU-R P.838 para obtenerlo.")
    perdida = motor.fspl_db(distancia / 1000, frecuencia * 1000)
    recibida = potencia + gt + gr - perdida - otras - lluvia * distancia / 1000
    margen = recibida - sensibilidad
    a, b, c = st.columns(3)
    a.metric("Potencia recibida estimada", f"{recibida:.2f} dBm", help=f"- TX **{potencia} dBm** + antenas **{gt+gr} dBi**.\n- Menos espacio libre **{perdida:.2f} dB**, otras pérdidas **{otras:.1f} dB** y lluvia **{lluvia*distancia/1000:.2f} dB**.")
    b.metric("Margen sobre sensibilidad", f"{margen:.2f} dB", help=f"- Potencia recibida menos sensibilidad **{sensibilidad} dBm**.\n- La sensibilidad debe corresponder a la tasa y modulación elegidas en el equipo.")
    c.metric("Margen tras la reserva", f"{margen-reserva:.2f} dB", help=f"- Margen disponible menos reserva **{reserva} dB**.\n- Un resultado positivo cubre la reserva solicitada en este cálculo.")
    a, b, c = st.columns(3)
    altura = a.slider("Altura de ambas antenas (m)", 1, 150, 30, key="rf_h", help='Altura de las dos antenas sobre el terreno de referencia. Al aumentarla se libera más espacio por encima del terreno y del obstáculo.')
    posicion = b.slider("Posición del obstáculo (% del trayecto)", 1, 99, 50, key="rf_pos", help='Ubicación del obstáculo entre ambas antenas. 50 % lo coloca justo en la mitad del enlace.')
    obstaculo = c.slider("Altura del obstáculo (m)", 0, 150, 10, key="rf_obs", help='Altura del obstáculo sobre el terreno local. Al subirla puedes invadir Fresnel o bloquear la línea directa.')
    x = np.linspace(0, distancia, 201)
    longitud_onda = 299792458 / (frecuencia * 1e9)
    r = np.sqrt(longitud_onda * x * (distancia-x) / distancia)
    # Tierra efectiva con k=4/3 y radio terrestre medio en metros.
    curvatura = x * (distancia-x) / (2 * (4/3) * 6371000)
    punto = distancia * posicion / 100
    radio = np.sqrt(longitud_onda * punto * (distancia-punto) / distancia)
    cima = obstaculo + punto * (distancia-punto) / (2 * (4/3) * 6371000)
    despeje = altura - cima - .6 * radio
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=altura+r, mode="lines", line=dict(width=0), showlegend=False))
    fig.add_trace(go.Scatter(x=x, y=altura-r, mode="lines", fill="tonexty", fillcolor="rgba(185,217,0,.25)", line=dict(width=0), name="Primera zona de Fresnel"))
    fig.add_trace(go.Scatter(x=x, y=altura-.6*r, mode="lines", line=dict(dash="dot"), name="Límite inferior del 60 %"))
    fig.add_trace(go.Scatter(x=x, y=curvatura, mode="lines", name="Terreno y curvatura efectiva"))
    fig.add_trace(go.Scatter(x=[0,distancia], y=[altura,altura], mode="lines+markers", name="Línea de vista"))
    fig.add_trace(go.Scatter(x=[punto,punto], y=[cima-obstaculo,cima], mode="lines", line=dict(width=7,color="#b42318"), name="Obstáculo"))
    fig.update_layout(height=360, xaxis_title="Distancia (m)", yaxis_title="Altura sobre referencia (m)", legend=dict(orientation="h",y=-.3), margin=dict(t=10))
    st.plotly_chart(fig, width="stretch", key="rf_fresnel")
    st.metric("Despeje adicional sobre el límite del 60 %", f"{despeje:.2f} m",
              help="- **Positivo** significa espacio libre adicional sobre el límite en la posición del obstáculo.\n- **Negativo** indica cuántos metros invade ese límite.")
    st.markdown("- El área verde muestra la **primera zona de Fresnel**. La línea punteada marca su límite inferior del **60 %** y la barra roja representa el obstáculo.\n"
                "- El dibujo amplía la escala vertical para que se aprecien alturas y despejes. La curva del terreno incluye la curvatura terrestre aproximada.\n"
                "- El **margen sobre sensibilidad** indica cuántos dB separan la señal del mínimo que requiere el receptor.\n"
                "- Un **margen tras la reserva negativo** indica un déficit. Por ejemplo, **−3 dB** significa que faltan 3 dB para cubrir la reserva elegida. El valor cero la cubre justo.")
    if despeje < 0 or np.min(altura-curvatura-.6*r) < 0:
        st.warning("El terreno o el obstáculo invade el despeje del 60 %. El cálculo de potencia en espacio libre requiere revisar la obstrucción y la difracción.")
    if margen < reserva:
        st.warning("La potencia estimada no cubre la reserva de desvanecimiento solicitada.")
    with st.expander("Cómo interpretar este experimento"):
        st.markdown("- La primera zona de Fresnel rodea la línea directa. Un obstáculo puede afectar la recepción incluso sin cortar esa línea.\n"
                    "- Su radio se calcula como la **raíz cuadrada de (longitud de onda × distancia al transmisor × distancia al receptor / distancia total)**. Todas las distancias se expresan en metros.\n"
                    "- Se comprueba un despeje del **60 % del radio** como criterio didáctico.\n"
                    "- El dibujo supone terreno plano, antenas a la misma altura y curvatura con **k = 4/3**. El perfil real y la refracción local requieren un estudio del sitio.\n"
                    "- La pérdida por lluvia es **dB/km × km** bajo lluvia uniforme. Los controles son supuestos de exploración y deben ajustarse a las fichas del equipo.\n"
                    "- El margen calculado no incorpora pérdidas adicionales por difracción ni determina por sí solo la capacidad o disponibilidad del enlace.")
        st.markdown("[Referencia de despeje y propagación ITU-R P.530](https://www.itu.int/rec/R-REC-P.530) · [Modelo de lluvia ITU-R P.838](https://www.itu.int/rec/R-REC-P.838)")



def proyectar_demanda(base, crecimiento, anos):
    return [base * (1 + crecimiento / 100) ** ano for ano in range(anos + 1)]


def mostrar_crecimiento(resultado):
    st.subheader("Qué pasa si crece la demanda")
    st.write('Explora cuánto tiempo podría alcanzar la capacidad actual si cada año aumenta el tráfico de la red.')
    with st.expander("Cómo usar esta sección", expanded=True):
        st.markdown('1. Configura dispositivos, distancia y condiciones en el panel. Así se calcula la **demanda actual**, es decir, la capacidad necesaria para atender ese tráfico.\n2. Elige un porcentaje anual y los años a explorar. **10 % anual** lleva una demanda de **100 Mbps a 110 Mbps** en un año y a **121 Mbps** en dos.\n3. Busca dónde la curva de demanda cruza cada línea horizontal. La tabla indica el primer año entero con demanda superior a la capacidad.')
    a, b = st.columns(2)
    crecimiento = a.slider("Crecimiento anual de la demanda (%)", 0, 50, 10, key="lab_crecimiento", help='Porcentaje adicional de tráfico cada año, aplicado sobre el año anterior. 0 % conserva la demanda actual.')
    anos = b.slider("Años a explorar", 1, 20, 5, key="lab_anos", help='Cantidad de años futuros que muestra la gráfica. La proyección comienza en el año 0, que representa el escenario actual.')
    base = resultado["ancho_banda_requerido_mbps"]
    demandas = proyectar_demanda(base, crecimiento, anos)
    a, b = st.columns(2)
    a.metric("Demanda actual", f"{base:,.2f} Mbps")
    b.metric(f"Demanda en el año {anos}", f"{demandas[-1]:,.2f} Mbps",
             help=f"- Base **{base:,.2f} Mbps** × (1 + **{crecimiento}/100**) elevado a **{anos}**.\n- Incluye los factores de simultaneidad y margen ya aplicados al escenario actual.")
    st.caption("El año 0 es el escenario actual. El porcentaje es un supuesto ajustable de crecimiento compuesto del tráfico. La distancia, las condiciones y los equipos se mantienen fijos durante la proyección.")
    if base == 0:
        st.info("Agrega dispositivos en el panel para explorar el crecimiento de una demanda mayor que cero.")
        return
    fig = go.Figure(go.Scatter(x=list(range(anos+1)), y=demandas, mode="lines+markers",
                               name="Demanda proyectada", line=dict(color="#526da2",width=4)))
    filas = []
    for medio in resultado["viables"]:
        capacidad = medio["capacidad_mbps"]
        saturacion = next((i for i, demanda in enumerate(demandas) if demanda > capacidad), None)
        fig.add_trace(go.Scatter(x=[0,anos], y=[capacidad,capacidad], mode="lines",
                                 name=medio["medio"], line=dict(dash="dot")))
        filas.append({"Medio viable actual":medio["medio"], "Capacidad (Mbps)":capacidad,
                      "Primer año con demanda superior a capacidad":f"Año {saturacion}" if saturacion is not None else f"Sin exceder hasta el año {anos}",
                      "Uso al final (%)":round(100*demandas[-1]/capacidad,1)})
    fig.update_layout(height=420, xaxis=dict(title="Años desde el escenario actual",dtick=1),
                      yaxis=dict(title="Demanda y capacidad (Mbps)",rangemode="tozero"),
                      legend=dict(orientation="h",y=-.25), margin=dict(t=10))
    st.plotly_chart(fig,width="stretch",key="lab_proyeccion")
    st.markdown("- La curva ascendente es la **demanda proyectada**. Las líneas horizontales son las capacidades de los medios viables hoy.\n"
                "- **Uso al final** compara demanda con capacidad. **80 %** deja un 20 % de capacidad libre; **120 %** significa que la demanda supera la capacidad en un 20 %.\n"
                "- **Sin exceder hasta el año elegido** solo cubre el período mostrado. Prueba más años para ampliar la comparación.")
    if filas:
        st.dataframe(filas,hide_index=True,width="stretch")
    else:
        st.info("El escenario actual carece de medios viables. Revisa los motivos de descarte en el recomendador.")
    with st.expander("Cómo interpretar la proyección"):
        st.markdown("- **Demanda futura = demanda actual × (1 + porcentaje anual / 100) elevado al número de años**.\n"
                    "- Cada línea horizontal representa la capacidad de un medio viable en las condiciones actuales.\n"
                    "- La tabla marca el primer año entero en que la demanda **supera** la capacidad. Al igualarla se alcanza el **100 %**.\n"
                    "- El modelo aplica el mismo crecimiento a toda la demanda. No predice cambios de equipo, costos ni condiciones del sitio.\n"
                    "- Los medios descartados en el escenario actual conservan sus motivos en el recomendador.")



def nuevo_reto(escenarios):
    anterior = st.session_state.get("reto_id")
    opciones = [k for k in escenarios if k != anterior] or list(escenarios)
    st.session_state["reto_id"] = random.choice(opciones)
    st.session_state["reto_revelado"] = False
    st.session_state.pop("reto_respuesta", None)


def mostrar_reto(escenarios):
    st.subheader("Modo reto")
    st.write('Pon a prueba lo aprendido eligiendo el medio que encabezará el ranking de un escenario.')
    with st.expander("Cómo usar esta sección", expanded=True):
        st.markdown('1. Lee los dispositivos, la distancia y las condiciones del escenario. Este reto usa sus propios datos, independientes del panel.\n2. Compara la demanda con el alcance y la capacidad de cada medio. Revisa también si se puede tender cable, hay interferencia o existe línea de vista.\n3. Elige una respuesta y pulsa **Revelar resultado**. Puedes elegir **Ningún medio es viable** si crees que todos incumplen algún requisito.\n4. Revisa el ranking y abre los motivos de descarte. Pulsa **Otro reto** para practicar con un escenario diferente.')
    st.caption("Elige qué medio quedará primero según las reglas y pesos del recomendador. El escenario del reto es independiente del panel de control.")
    if not escenarios:
        st.info("Agrega escenarios de ejemplo para iniciar un reto.")
        return
    if st.session_state.get("reto_id") not in escenarios:
        nuevo_reto(escenarios)
    st.button("Otro reto", on_click=nuevo_reto, args=(escenarios,), key="reto_nuevo")
    escenario = escenarios[st.session_state["reto_id"]]
    entrada = escenario["entrada"]
    st.write(f"**{escenario['descripcion']} · {entrada['distancia_m']:,} m**")
    nombres = {"pcs":"PCs", "camaras_ip":"Cámaras IP", "videollamadas":"Videollamadas", "servidores":"Servidores"}
    st.write(" · ".join(f"{nombres[k]} **{v}**" for k,v in entrada["dispositivos"].items()))
    condiciones = entrada["condiciones"]
    etiquetas = {"alta_emi":"Alta interferencia electromagnética", "se_puede_cablear":"Es posible tender cable",
                 "linea_de_vista":"Línea de vista despejada", "priorizar_presupuesto":"Priorizar bajo presupuesto"}
    st.markdown("\n".join(f"- {nombre} · **{'Sí' if condiciones[k] else 'No'}**" for k,nombre in etiquetas.items()))
    resultado = motor.evaluar(entrada)
    st.write(f"Demanda calculada · **{resultado['ancho_banda_requerido_mbps']:,.2f} Mbps**")
    st.caption("Pesos del ranking · " + " · ".join(f"{k.capitalize()} {v:.0%}" for k,v in resultado["pesos_usados"].items()))
    respuesta = st.selectbox("¿Qué medio quedará primero?", list(motor.MEDIOS)+["ninguno"],
                             format_func=lambda k: "Ningún medio es viable" if k=="ninguno" else motor.MEDIOS[k]["nombre"],
                             index=None, placeholder="Selecciona tu respuesta", key="reto_respuesta",
                             disabled=st.session_state.get("reto_revelado",False))
    if st.button("Revelar resultado", disabled=respuesta is None, key="reto_revelar"):
        st.session_state["reto_revelado"] = True
        st.rerun()
    if not st.session_state.get("reto_revelado",False):
        return
    ganador = resultado["recomendado"] or "ninguno"
    if respuesta == ganador:
        st.success("Acertaste según el ranking del modelo.")
    else:
        st.info("La respuesta del modelo es " + ("ningún medio viable." if ganador=="ninguno" else motor.MEDIOS[ganador]["nombre"]+"."))
    st.markdown("- Primero se excluyen los medios que incumplen requisitos. Después se ordenan los viables por un puntaje de **0 a 100**.\n"
                "- Los **pesos** indican cuánto influye cada criterio. Un peso de **50 %** para costo hace que ese criterio aporte hasta **50 puntos**.\n"
                "- Costo favorece alternativas económicas; margen favorece capacidad sobrante; fiabilidad refleja la vulnerabilidad a interferencias usada por el modelo. Los puntos aportados se suman para formar el resultado.")
    for posicion, medio in enumerate(resultado["viables"],1):
        st.markdown(f"**{posicion}. {medio['medio']} · {medio['puntaje']:.1f}/100**")
        st.write(f"Ofrece {medio['capacidad_mbps']:,.1f} Mbps frente a una demanda de {resultado['ancho_banda_requerido_mbps']:,.2f} Mbps. "
                 f"Costo estimado de materiales: ${medio['costo_mxn']:,.2f} MXN.")
        aportes = medio["aportes"]
        st.caption("Puntos aportados al resultado · " + " · ".join(f"{k.capitalize()} {v:.1f}" for k,v in aportes.items()))
    with st.expander("Por qué se descartaron los demás medios", expanded=not resultado["viables"]):
        for medio in resultado["descartados"]:
            st.markdown(f"**{medio['medio']}**")
            for motivo in medio["motivos"]:
                st.markdown(f"- {motivo}")
    st.caption("El ganador depende de las condiciones, los datos y la ponderación del modelo. El costo es aproximado.")
