# TeleCom · Simulador y recomendador de enlaces de telecomunicaciones

Aplicación web local que ayuda a decidir **qué medio de transmisión conviene usar** para conectar una red, según la demanda de ancho de banda, la distancia y las condiciones del lugar. Además incluye un **laboratorio interactivo** para entender, de forma visual, cómo se comportan las señales, la capacidad y el retardo en cada medio.

Está hecha en Python con [Streamlit](https://streamlit.io) y funciona completamente en el equipo del usuario, sin conexión a servidores externos.
Proyecto final para la asignatura de Fundamentos de Telecomunicaciones. 

---

## ¿Qué hace?

1. **Recibe un escenario**: cuántos dispositivos hay (PCs, cámaras IP, videollamadas, servidores), la distancia del enlace y las condiciones del entorno.
2. **Calcula el ancho de banda requerido** a partir de esos dispositivos.
3. **Descarta** los medios que no cumplen algún requisito, indicando el motivo técnico de cada descarte.
4. **Ordena** los medios viables con un puntaje de 0 a 100 que combina costo, margen de ancho de banda y resistencia a la interferencia.
5. **Explica** por qué ganó el medio recomendado, con gráficas y desglose del puntaje.

### Medios evaluados

| Tipo | Medios |
|---|---|
| Guiados (cable) | UTP Cat 5e, Cat 6 y Cat 6A · Coaxial RG-59 y RG-6 · Fibra multimodo OM3 · Fibra monomodo OS2 |
| No guiados (aire) | Wi-Fi 6 (802.11ax) · Radioenlace 5 GHz punto a punto · Microondas terrestre 24 GHz |

---

## Secciones de la aplicación

### Pestaña «Recomendador»
- **Panel lateral** con escenarios de ejemplo (oficina pequeña, nave industrial con interferencia, enlace rural de 5 km y un caso sin solución) y controles para ajustar dispositivos, distancia y condiciones:
  - Alta interferencia electromagnética (EMI)
  - Terreno imposible de cablear
  - Línea de vista despejada
  - Priorizar bajo presupuesto
  - Ajuste manual de los pesos del ranking
- **Ranking de medios viables** con puntaje, costo estimado y desglose.
- **Gráficas**: costo de materiales contra capacidad, y curva de atenuación por medio.
- **Medios descartados** con la razón de cada descarte.
- **Escenarios guardados**: se pueden guardar, cargar y compartir como archivos `.json`.

### Pestaña «Laboratorio»
| Sección | Qué permite explorar |
|---|---|
| Simulador de señal | Cómo la pérdida y el ruido degradan una señal digital (texto o patrón de bits) |
| Capacidad contra distancia | Cómo cae la velocidad útil de cada medio al aumentar la distancia |
| Retardo y paquete | Tiempo de propagación y transmisión según el medio |
| Enlace inalámbrico | Balance de enlace de radio y margen de desvanecimiento |
| Qué pasa si… | Proyección del crecimiento de la demanda a varios años |
| Modo reto | Adivina qué medio quedará primero en un escenario y compara con el modelo |

---

## Cómo se calcula (resumen)

- **Ancho de banda requerido** = dispositivos × consumo × factor de simultaneidad (0.7) × margen técnico (1.25).
- **Atenuación en cable** = dB/km × distancia.
- **Pérdida en espacio libre (Friis)**: `FSPL = 20·log₁₀(d km) + 20·log₁₀(f MHz) + 32.44`.
- **Balance de enlace** de radio con margen de desvanecimiento de 10 dB; la capacidad útil de radioenlace y microondas es la mitad de la anunciada.
- **Costo** = equipo + costo por metro × distancia.
- **Puntaje** = costo, margen de ancho de banda y resistencia a EMI (pesos por defecto 30 %, 30 % y 40 %; con «priorizar presupuesto», 50 %, 30 % y 20 %).

El detalle completo, con ejemplos y limitaciones, está en [`METODOLOGIA.md`](METODOLOGIA.md).

---

## Requisitos

- Python 3.10 o superior
- Las librerías de `requirements.txt`: `streamlit`, `plotly`, `pandas`, `numpy` y `pytest`

---

## Instalación y ejecución

### Windows
1. Instala Python desde <https://www.python.org/downloads/> y **marca la casilla «Add python.exe to PATH»**.
2. Descomprime el proyecto y abre una ventana de comandos dentro de la carpeta (escribe `cmd` en la barra de direcciones del explorador y pulsa Enter).
3. Instala las dependencias:
   ```
   python -m pip install -r requirements.txt
   ```
4. Haz doble clic en **`Iniciar_TeleCom.cmd`**. Se abrirá el navegador en <http://localhost:8501>. Mantén abierta la ventana negra mientras uses la aplicación.

### Mac / Linux
```bash
python3 -m pip install -r requirements.txt
python3 -m streamlit run app.py
```
Después abre <http://localhost:8501>.

> Hay una guía paso a paso para personas sin experiencia técnica en `INSTRUCCIONES_TeleCom.txt`.

---

## Pruebas y validación

```bash
python -m pytest            # pruebas automáticas del motor y del formato de escenarios
python validar_medios.py    # valida medios.json (debe terminar en OK)
```

`validar_medios.py` comprueba que cada medio tenga los campos obligatorios y fuentes existentes. Los mensajes `AVISO` son advertencias de datos por confirmar, no errores.

---

## Estructura del proyecto

```
TeleCom-datos-calidad/
├── app.py                    Interfaz principal (Streamlit): recomendador y navegación
├── laboratorio.py            Experimentos interactivos del laboratorio
├── motor.py                  Motor de cálculo: evaluación, ranking y curvas de atenuación
├── archivo_escenario.py      Lectura y validación de escenarios en JSON
├── evaluador_referencia.py   Compatibilidad con el evaluador inicial
├── validar_medios.py         Validador de la base de datos de medios
├── medios.json               Catálogo de medios: atenuación, alcances, costos y fuentes
├── escenarios.json           Escenarios de ejemplo
├── explicaciones.json        Textos explicativos mostrados en la interfaz
├── interfaz.css              Estilos de la interfaz
├── .streamlit/config.toml    Tema visual
├── Iniciar_TeleCom.cmd       Lanzador para Windows
├── test_evaluar.py           Pruebas de la evaluación
├── test_motor_extra.py       Pruebas adicionales del motor
├── METODOLOGIA.md            Origen de los datos, fórmulas y limitaciones
├── FUENTES.md                Fuentes consultadas y datos por verificar
└── requirements.txt          Dependencias de Python
```

---

## Origen y calidad de los datos

Cada valor del catálogo lleva una etiqueta que indica qué tan firme es:

- **Norma**: atenuación y alcances de los medios guiados (ANSI/TIA-568-C.2, TIA-568.3-D, ISO/IEC 11801, IEEE 802.3).
- **Hoja de fabricante o medición**: radioenlace, microondas, coaxial, Wi-Fi 6 y videollamada.
- **Precio de tienda**: pesos mexicanos, consultados entre el 26 de noviembre y el 1 de diciembre de 2026 (catálogo actualizado el 7 de diciembre de 2026).
- **Supuesto**: lo que no pudo respaldarse con una fuente, marcado como tal.

Las fuentes completas están en [`FUENTES.md`](FUENTES.md).

---

## Limitaciones

- Los consumos por dispositivo, el factor de simultaneidad y el margen técnico son **supuestos**.
- El alcance y la velocidad de Wi-Fi 6 provienen de una sola prueba y no consideran paredes.
- El precio del microondas corresponde a un listado agotado; el IVA del cable RG-6 y las referencias de RG-59 están pendientes de confirmar.
- Los pesos del ranking y la tabla de fiabilidad frente a EMI son decisiones de diseño del motor, no datos de una norma.
- No se modela la atenuación por lluvia en 24 GHz ni los costos de instalación, torres o alineación de antenas.
- El régimen de uso de la banda de 24 GHz en México está por confirmar.

**Los precios son de referencia: reconfírmalos antes de comprar o de presentar el proyecto.**
