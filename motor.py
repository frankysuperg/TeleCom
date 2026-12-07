"""Motor de evaluación de medios de transmisión (Persona 1).

Contrato con la interfaz (Persona 2):
    evaluar(entrada) -> dict
    curva_atenuacion(medio_id, distancia_max_m) -> dict para graficar

Todo sale de medios.json (Persona 3): aquí no hay números mágicos de medios,
solo la lógica. Los pesos del ranking y la fiabilidad por EMI son SUPUESTOS
del motor y están como constantes arriba para que se vean y se puedan citar.
"""
import json
import math
import os
import re

# guarda cada medio por su id.
RUTA_MEDIOS = os.environ.get(
    "MEDIOS_JSON",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "medios.json"),
)
with open(RUTA_MEDIOS, encoding="utf-8") as _f:
    _D = json.load(_f)
MEDIOS = {m["id"]: m for m in _D["medios"]}

# ---------------------------------------------------------------- supuestos
PESOS_NORMAL = {"costo": 0.30, "margen": 0.30, "fiabilidad": 0.40}
PESOS_PRESUPUESTO = {"costo": 0.50, "margen": 0.30, "fiabilidad": 0.20}

# Fiabilidad 0-1 según vulnerabilidad a EMI del medio (campo del JSON).
FIABILIDAD_NORMAL = {"nula": 1.0, "baja": 0.90, "media": 0.75, "alta": 0.60}
FIABILIDAD_ALTA_EMI = {"nula": 1.0, "baja": 0.80, "media": 0.40, "alta": 0.0}

_MOD_BITS = {"BPSK": 1, "QPSK": 2, "16QAM": 4, "64QAM": 6, "256QAM": 8}


# ------------------------------------------------------------------ fórmulas
def fspl_db(d_km, f_mhz):
    """Pérdida en espacio libre (Friis): 20log10(d_km)+20log10(f_MHz)+32.44."""
    if d_km <= 0 or f_mhz <= 0:
        raise ValueError("d_km y f_mhz deben ser > 0")
    return 20 * math.log10(d_km) + 20 * math.log10(f_mhz) + 32.44


def atenuacion_total_db(medio_id, d_m):
    """Medios guiados: dB/km * km. Devuelve None si el medio no tiene dB/km."""
    dbkm = MEDIOS[medio_id]["atenuacion"].get("db_por_km")
    return None if dbkm is None else round(dbkm * d_m / 1000, 2)


def ancho_banda_requerido(disp):
    """suma(dispositivos * consumo) * simultaneidad * margen técnico."""
    p = _D["parametros_dispositivos_mbps"]
    c = _D["parametros_calculo"]
    claves = {"pcs": "pc", "camaras_ip": "camara_ip",
              "videollamadas": "videollamada", "servidores": "servidor"}
    desglose = {}
    for k_entrada, k_param in claves.items():
        n = disp.get(k_entrada, 0)
        if type(n) is not int or n < 0:
            raise ValueError(f"{k_entrada} debe ser un entero no negativo")
        desglose[k_entrada] = round(n * p[k_param]["valor"], 2)
    base = sum(desglose.values())
    sim = c["factor_simultaneidad"]["valor"]
    mar = c["margen_tecnico"]["valor"]
    total = round(base * sim * mar, 1)
    return total, {"por_dispositivo_mbps": desglose, "suma_base_mbps": round(base, 2),
                   "factor_simultaneidad": sim, "margen_tecnico": mar}


def _eficiencia_mcs(nombre):
    """'64QAM 2/3' -> bits/símbolo * tasa de código."""
    mod, num, den = re.match(r"(\w+)\s+(\d+)/(\d+)", nombre).groups()
    return _MOD_BITS[mod] * int(num) / int(den)


# ------------------------------------------------------------ capacidad real
def _capacidad(m, d):
    """Devuelve (capacidad_mbps, info). capacidad 0 = no hay enlace a esa distancia."""
    if m["tipo"] == "guiado":
        for t in m["velocidad_por_distancia"]:
            if d <= t["hasta_m"]:
                return t["mbps"], {"hasta_m": t["hasta_m"]}
        return 0, {}

    dmax = m.get("distancia_max_m")
    fspl = fspl_db(d / 1000, m["frecuencia_mhz"])
    if m["modelo_alcance"] in ("distancia_fija", "referencia_medida"):
        return (m["velocidad_real_estimada_mbps"] if d <= dmax else 0), {"fspl_db": round(fspl, 2)}
    gan = m["ganancia_antena_dbi"]
    fade = m["margen_desvanecimiento_db"]

    if m.get("tabla_mcs"):
        # Radioenlace: se elige el MCS más rápido cuyo nivel (con margen) alcance
        # la sensibilidad. Velocidad ~ proporcional a la eficiencia espectral
        # (estimación: la tasa por MCS del datasheet sigue pendiente).
        eff_max = max(_eficiencia_mcs(x["mod"]) for x in m["tabla_mcs"])
        mejor, mejor_margen = None, -1e9
        for x in m["tabla_mcs"]:
            prx = x["tx_dbm"] + 2 * gan - fspl
            margen = prx - fade - x["sens_dbm"]
            mejor_margen = max(mejor_margen, margen)
            if margen >= 0:
                eff = _eficiencia_mcs(x["mod"])
                if mejor is None or eff > mejor[0]:
                    mejor = (eff, x["mod"], prx)
        info = {"fspl_db": round(fspl, 2), "mejor_margen_db": round(mejor_margen, 1)}
        if mejor is None:
            return 0, info
        info.update(mcs=mejor[1], prx_dbm=round(mejor[2], 1))
        base = m["velocidad_nominal_mbps"] * m["fraccion_sentido"]
        return round(base * mejor[0] / eff_max, 1), info

    prx = m["eirp_dbm"] + gan - fspl
    info = {"fspl_db": round(fspl, 2), "prx_dbm": round(prx, 1)}
    for modo in m["tabla_fdd"]:
        if prx - fade >= modo["sens_dbm"]:
            info.update(mcs=modo["mod"], agregada_mbps=modo["agregada_mbps"])
            return modo["agregada_mbps"] / 2, info
    info["mejor_margen_db"] = round(prx - fade - min(t["sens_dbm"] for t in m["tabla_fdd"]), 1)
    return 0, info


def capacidad_a_distancia(medio_id, distancia_m):
    """Capacidad del perfil a esa distancia, antes de aplicar condiciones del sitio."""
    medio = MEDIOS[medio_id]
    limite = medio.get("distancia_max_m")
    if limite is not None and distancia_m > limite:
        return None if medio.get("modelo_alcance") == "referencia_medida" else 0
    return _capacidad(medio, distancia_m)[0]


# --------------------------------------------------------------------- filtros
def _motivos(m, d, bw, cond):
    """Todas las razones de descarte (lista de (codigo, texto)) y la capacidad."""
    r = []
    if m["tipo"] == "guiado" and not cond["se_puede_cablear"]:
        r.append(("cableado", "No se puede tender cable y es un medio guiado"))
    if m["tipo"] == "no_guiado" and m.get("requiere_linea_vista") and not cond["linea_de_vista"]:
        r.append(("linea_vista", "Requiere línea de vista y el sitio no la tiene"))
    if cond["alta_emi"] and m["vulnerabilidad_emi"] == "alta":
        r.append(("emi", f"Alta EMI en el sitio y {m['nombre']} es muy vulnerable a interferencia"))
    dmax = m.get("distancia_max_m")
    cap, info = 0, {}
    if dmax and d > dmax:
        if m.get("modelo_alcance") == "referencia_medida":
            r.append(("distancia", f"A {d:g} m falta una medición: el perfil de rendimiento disponible cubre hasta {dmax:g} m."))
        else:
            r.append(("distancia", f"Distancia {d:g} m excede el máximo de {dmax:g} m"))
    else:
        cap, info = _capacidad(m, d)
        if cap == 0:
            r.append(("balance_enlace",
                      f"Balance de enlace insuficiente a {d:g} m "
                      f"(faltan {abs(info.get('mejor_margen_db', 0)):g} dB)"))
        elif cap < bw:
            r.append(("velocidad", f"Velocidad insuficiente a {d:g} m: ofrece {cap:g} Mbps "
                                   f"y se requieren {bw:g} Mbps"))
    return r, cap, info


# ----------------------------------------------------------------------- API
def _validar(entrada):
    disp = entrada.get("dispositivos", {})
    d = entrada.get("distancia_m")
    if type(d) not in (int, float) or not math.isfinite(d) or d <= 0:
        raise ValueError("distancia_m debe ser > 0")
    c = entrada.get("condiciones", {})
    cond = {"alta_emi": bool(c.get("alta_emi", False)),
            "se_puede_cablear": bool(c.get("se_puede_cablear", True)),
            "linea_de_vista": bool(c.get("linea_de_vista", False)),
            "priorizar_presupuesto": bool(c.get("priorizar_presupuesto", False))}
    return disp, d, cond


def _pesos(entrada, cond):
    p = entrada.get("pesos") or (PESOS_PRESUPUESTO if cond["priorizar_presupuesto"] else PESOS_NORMAL)
    p = {k: max(float(p.get(k, 0)), 0.0) for k in ("costo", "margen", "fiabilidad")}
    s = sum(p.values())
    if s == 0:
        raise ValueError("Los pesos no pueden ser todos cero")
    if not math.isfinite(s):
        raise ValueError("Los pesos deben ser finitos")
    return {k: v / s for k, v in p.items()}


def evaluar(entrada):
    """entrada = {dispositivos:{pcs,camaras_ip,videollamadas,servidores},
                  distancia_m, condiciones:{alta_emi,se_puede_cablear,
                  linea_de_vista,priorizar_presupuesto}, pesos?:{costo,margen,fiabilidad}}"""
    disp, d, cond = _validar(entrada)
    bw, desglose_bw = ancho_banda_requerido(disp)
    pesos = _pesos(entrada, cond)
    fiab_tabla = FIABILIDAD_ALTA_EMI if cond["alta_emi"] else FIABILIDAD_NORMAL

    viables, descartados = [], []
    for m in _D["medios"]:
        motivos, cap, info = _motivos(m, d, bw, cond)
        if motivos:
            descartados.append({"id": m["id"], "medio": m["nombre"], "tema": m["tema"],
                                "motivo": motivos[0][1], "codigo": motivos[0][0],
                                "motivos": [t for _, t in motivos]})
            continue
        c = m["costo"]
        cable = round(c["por_metro_mxn"] * d, 2)
        viables.append({
            "id": m["id"], "medio": m["nombre"], "tipo": m["tipo"], "tema": m["tema"],
            "costo_mxn": round(c["equipo_mxn"] + cable, 2),
            "costo_desglose": {"equipo_mxn": c["equipo_mxn"], "cable_mxn": cable},
            "capacidad_mbps": cap, "margen_mbps": round(cap - bw, 1),
            "atenuacion_total_db": atenuacion_total_db(m["id"], d),
            "fspl_db": info.get("fspl_db"), "detalle_enlace": info,
            "fiabilidad": fiab_tabla[m["vulnerabilidad_emi"]],
            "confianza_datos": m["confianza"], "por_verificar": m.get("verificar", []),
        })

    if viables:
        cmin = max(min(v["costo_mxn"] for v in viables), 0.01)
        for v in viables:
            sub = {"costo": cmin / max(v["costo_mxn"], 0.01),
                   "margen": min(v["margen_mbps"] / max(bw, 1), 1.0),
                   "fiabilidad": v["fiabilidad"]}
            v["subpuntajes"] = {k: round(100 * x, 1) for k, x in sub.items()}
            v["aportes"] = {k: pesos[k] * v["subpuntajes"][k] for k in pesos}
            v["puntaje"] = round(sum(v["aportes"].values()), 1)
        viables.sort(key=lambda v: (-v["puntaje"], v["costo_mxn"], v["id"]))

    return {"ancho_banda_requerido_mbps": bw, "desglose_ancho_banda": desglose_bw,
            "pesos_usados": pesos, "recomendado": viables[0]["id"] if viables and bw > 0 else None,
            "viables": viables, "descartados": descartados}


def curva_atenuacion(medio_id, distancia_max_m, puntos=60):
    """Datos para la gráfica de atenuación: cable (dB/km*d) o FSPL (Friis)."""
    m = MEDIOS[medio_id]
    xs = [distancia_max_m * (i + 1) / puntos for i in range(puntos)]
    if m["tipo"] == "guiado":
        ys = [round(m["atenuacion"]["db_por_km"] * x / 1000, 3) for x in xs]
        return {"x_m": xs, "y_db": ys, "tipo": "atenuacion_cable",
                "etiqueta": f"Atenuación de {m['nombre']} ({m['atenuacion']['referencia']})"}
    ys = [round(fspl_db(x / 1000, m["frecuencia_mhz"]), 3) for x in xs]
    return {"x_m": xs, "y_db": ys, "tipo": "fspl",
            "etiqueta": f"Pérdida en espacio libre a {m['frecuencia_mhz']} MHz (Friis)"}


if __name__ == "__main__":
    esc = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                      "escenarios.json"), encoding="utf-8"))
    for nombre, e in esc.items():
        r = evaluar(e["entrada"])
        print(f"\n== {nombre}: {e['descripcion']}\n   BW requerido: {r['ancho_banda_requerido_mbps']} Mbps")
        for v in r["viables"]:
            print(f"   ✔ {v['puntaje']:5.1f}  {v['medio']:<42} ${v['costo_mxn']:>10,.2f}  margen {v['margen_mbps']} Mbps")
        for x in r["descartados"]:
            print(f"   ✘ {x['medio']:<42} {x['motivo']}")
