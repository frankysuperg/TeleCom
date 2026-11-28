"""Evaluador de REFERENCIA (stub) para validar datos y desbloquear a la interfaz.
No sustituye al motor de Persona 1: usa la misma firma evaluar(entrada)."""
import json, math, os
_D = json.load(open(os.path.join(os.path.dirname(__file__), "medios.json"), encoding="utf-8"))

def fspl_db(d_km, f_mhz):
    return 20*math.log10(d_km) + 20*math.log10(f_mhz) + 32.44

def ancho_banda_requerido(disp):
    p = _D["parametros_dispositivos_mbps"]; c = _D["parametros_calculo"]
    base = (disp.get("pcs",0)*p["pc"]["valor"] + disp.get("camaras_ip",0)*p["camara_ip"]["valor"]
            + disp.get("videollamadas",0)*p["videollamada"]["valor"] + disp.get("servidores",0)*p["servidor"]["valor"])
    return round(base*c["factor_simultaneidad"]["valor"]*c["margen_tecnico"]["valor"], 1)

def _capacidad(m, d):
    if m["tipo"] == "guiado":
        for t in m["velocidad_por_distancia"]:
            if d <= t["hasta_m"]: return t["mbps"]
        return 0
    if m["modelo_alcance"] == "distancia_fija":
        return m["velocidad_real_estimada_mbps"] if d <= m["distancia_max_m"] else 0
    if m.get("distancia_max_m") and d > m["distancia_max_m"]: return 0
    d_km = d/1000
    if m["id"] == "radio_5ghz":
        prx = m["potencia_tx_dbm"] + 2*m["ganancia_antena_dbi"] - fspl_db(d_km, m["frecuencia_mhz"])
        return m["velocidad_real_estimada_mbps"] if prx - m["margen_desvanecimiento_db"] >= m["sensibilidad_rx_dbm"] else 0
    prx = m["eirp_dbm"] + m["ganancia_antena_dbi"] - fspl_db(d_km, m["frecuencia_mhz"])
    return m["velocidad_real_estimada_mbps"] if prx > -80 else 0

def evaluar(entrada):
    bw = ancho_banda_requerido(entrada["dispositivos"]); d = entrada["distancia_m"]; cond = entrada["condiciones"]
    viables, desc = [], []
    for m in _D["medios"]:
        motivo = None
        if m["tipo"] == "guiado" and not cond["se_puede_cablear"]: motivo = "No se puede tender cable"
        elif m["tipo"] == "no_guiado" and m["requiere_linea_vista"] and not cond["linea_de_vista"]: motivo = "Requiere línea de vista"
        elif cond["alta_emi"] and m["vulnerabilidad_emi"] == "alta": motivo = "Alta EMI: medio vulnerable"
        elif m.get("distancia_max_m") and d > m["distancia_max_m"]: motivo = f"Distancia {d} m excede el máximo ({m['distancia_max_m']} m)"
        else:
            cap = _capacidad(m, d)
            if cap == 0: motivo = "Sin enlace viable a esa distancia (balance de enlace)"
            elif cap < bw: motivo = f"Velocidad insuficiente ({cap} Mbps < {bw} Mbps)"
        if motivo: desc.append({"id": m["id"], "medio": m["nombre"], "motivo": motivo}); continue
        cap = _capacidad(m, d); c = m["costo"]; costo = round(c["equipo_mxn"] + c["por_metro_mxn"]*d, 2)
        viables.append({"id": m["id"], "medio": m["nombre"], "costo_mxn": costo, "margen_mbps": round(cap-bw,1)})
    if viables:
        cmax = max(v["costo_mxn"] for v in viables) or 1
        for v in viables:
            fiab = 1.0 if next(x for x in _D["medios"] if x["id"]==v["id"])["inmune_emi"] else 0.6
            w = (0.5 if cond["priorizar_presupuesto"] else 0.3)
            v["puntaje"] = round(100*(w*(1-v["costo_mxn"]/cmax) + 0.3*min(v["margen_mbps"]/max(bw,1),1) + (0.7-w)*fiab), 1)
        viables.sort(key=lambda v: -v["puntaje"])
    return {"ancho_banda_requerido_mbps": bw, "viables": viables, "descartados": desc}
