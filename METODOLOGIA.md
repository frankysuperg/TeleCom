# Fuentes y metodología

## 1. De dónde salen los datos

Cada valor del sistema tiene una etiqueta que indica qué tan firme es:

- **Norma:** atenuación y alcances de los medios guiados. Para UTP usamos la pérdida del canal de 100 m a 100 MHz (ANSI/TIA-568-C.2): 24.0 dB en Cat 5e, 21.3 dB en Cat 6 y 20.9 dB en Cat 6A. Para fibra usamos TIA-568.3-D (multimodo OM3, 3.0 dB/km) e ISO/IEC 11801 (monomodo OS2, 0.4 dB/km). Los alcances por velocidad vienen de IEEE 802.3, por ejemplo 10GBASE-T en Cat 6 hasta 55 m.
- **Hoja de fabricante o medición:**
  - **Radioenlace:** Ubiquiti LiteBeam 5AC Gen2, con potencia, ganancia, sensibilidad por modulación y 450 Mbps de rendimiento total anunciado.
  - **Microondas:** Ubiquiti airFiber 24, con sensibilidad y capacidad por modulación.
  - **Coaxial:** kit Planet LRP-101C-KIT, con tasas de 93 a 55 Mbps según la distancia.
  - **Wi-Fi 6:** una prueba medida de 97 MB/s a 10 m con canal de 80 MHz.
  - **Videollamada:** 3.8 Mbps según Zoom.
- **Precio de tienda:** Cyberpuerta, Syscom, Newegg México, RimeIT, Morph Wifi y Link Energy, en pesos con IVA, consultados entre el 26 de noviembre y el 1 de diciembre de 2026.
- **Supuesto:** lo que no pudimos respaldar con una fuente. Está marcado como tal en el JSON y lo declaramos abiertamente.

## 2. Cómo se calcula

- **Ancho de banda requerido** = suma de dispositivos × su consumo × factor de simultaneidad (0.7) × margen técnico (1.25).
- **Atenuación total (medios guiados)** = dB/km × distancia. Ejemplo: Cat 5e a 80 m pierde 240 × 0.08 = 19.2 dB.
- **Pérdida en espacio libre (fórmula de Friis):** FSPL = 20·log₁₀(d en km) + 20·log₁₀(f en MHz) + 32.44. A 5 km y 5.8 GHz da 121.7 dB.
- **Balance de enlace:** potencia recibida = potencia de transmisión + ganancia de ambas antenas − FSPL. El enlace es viable si, con un margen de desvanecimiento de 10 dB, la potencia recibida supera la sensibilidad del receptor. En radioenlace y microondas, la capacidad útil es la mitad de la anunciada, porque esa tasa se reparte entre los dos sentidos.
- **Costo** = equipo + costo por metro × distancia.
- **Puntaje (0 a 100)** = combinación de costo, margen de ancho de banda y resistencia a EMI, con pesos de 30%, 30% y 40%. Cuando se activa "priorizar presupuesto", los pesos pasan a 50%, 30% y 20%.

## 3. Por qué se descarta un medio

Cada descarte trae su motivo técnico: velocidad insuficiente, distancia sobre el máximo, medio vulnerable a EMI, falta de línea de vista o imposibilidad de tender cable.

- **Nave industrial con alta EMI (240 Mbps requeridos):** el UTP y el Wi-Fi 6 se descartan por vulnerabilidad a la interferencia. El radioenlace se descarta porque ofrece solo 225 Mbps. Gana la fibra monomodo, con un costo aproximado de $4,806.
- **Enlace rural de 5 km:** se descartan todos los medios guiados porque no se puede tender cable. Gana el radioenlace de 5 GHz por costo, unos $4,241 contra unos $83,398 del microondas.

## 4. Limitaciones

- Los consumos de PC (5 Mbps), cámara IP (4 Mbps) y servidor (100 Mbps), el factor de simultaneidad y el margen técnico son supuestos.
- El alcance de Wi-Fi 6 (10 m) y su velocidad (776 Mbps) salen de una sola prueba, y no se consideran paredes.
- El precio del microondas corresponde a un listado agotado.
- Los pesos del ranking y la tabla de fiabilidad frente a EMI son decisiones de diseño del motor, no datos de una norma.
- No se modela la atenuación por lluvia en 24 GHz ni el costo de instalación, torres o alineación.
- El régimen de uso de la banda de 24 GHz en México está por confirmar.
