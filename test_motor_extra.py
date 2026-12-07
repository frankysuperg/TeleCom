"""Pruebas propias del motor (Persona 1). Correr:  pytest -v test_motor_extra.py"""
import pytest
import motor


def _entrada(d, pcs=5, **cond):
    c = {"alta_emi": False, "se_puede_cablear": True, "linea_de_vista": True,
         "priorizar_presupuesto": False}
    c.update(cond)
    return {"dispositivos": {"pcs": pcs, "camaras_ip": 0, "videollamadas": 0, "servidores": 0},
            "distancia_m": d, "condiciones": c}


def _por_id(lista, id_):
    return next(x for x in lista if x["id"] == id_)


def test_atenuacion_total_cat5e_100m():
    # 240 dB/km * 0.1 km = 24.0 dB (canal de 100 m, TIA-568-C.2)
    assert motor.atenuacion_total_db("utp_cat5e", 100) == pytest.approx(24.0)


def test_enlace_om3_con_convertidores_gigabit():
    for distancia in (250, 550):
        r = motor.evaluar(_entrada(distancia))
        assert _por_id(r["viables"], "fibra_om3")["capacidad_mbps"] == 1000

    por_distancia = motor.evaluar(_entrada(551))
    assert _por_id(por_distancia["descartados"], "fibra_om3")["codigo"] == "distancia"
    por_demanda = motor.evaluar(_entrada(250, pcs=250))
    assert _por_id(por_demanda["descartados"], "fibra_om3")["codigo"] == "velocidad"


def test_atenuacion_fibra_os2_10km():
    assert motor.atenuacion_total_db("fibra_os2", 10000) == pytest.approx(4.0)


def test_atenuacion_none_en_inalambricos():
    assert motor.atenuacion_total_db("radio_5ghz", 1000) is None


def test_curva_guiado_es_lineal_y_creciente():
    c = motor.curva_atenuacion("utp_cat6", 100, puntos=10)
    assert c["tipo"] == "atenuacion_cable"
    assert all(b > a for a, b in zip(c["y_db"], c["y_db"][1:]))
    assert c["y_db"][-1] == pytest.approx(21.3)


def test_curva_inalambrico_usa_fspl():
    c = motor.curva_atenuacion("radio_5ghz", 5000, puntos=5)
    assert c["tipo"] == "fspl"
    assert c["y_db"][-1] == pytest.approx(motor.fspl_db(5, 5800), abs=0.01)


def test_radio_velocidad_depende_de_la_distancia():
    cerca = _por_id(motor.evaluar(_entrada(1000, se_puede_cablear=False))["viables"], "radio_5ghz")
    lejos = _por_id(motor.evaluar(_entrada(20000, se_puede_cablear=False))["viables"], "radio_5ghz")
    assert cerca["capacidad_mbps"] == pytest.approx(225)
    assert 0 < lejos["capacidad_mbps"] < cerca["capacidad_mbps"]


def test_microondas_limite_13km():
    ok = motor.evaluar(_entrada(13000, se_puede_cablear=False))
    no = motor.evaluar(_entrada(13001, se_puede_cablear=False))
    assert "microondas_24ghz" in [v["id"] for v in ok["viables"]]
    assert "microondas_24ghz" in [d["id"] for d in no["descartados"]]


def test_descartado_trae_motivo_y_codigo():
    r = motor.evaluar(_entrada(80, linea_de_vista=False))
    d = _por_id(r["descartados"], "wifi6")
    assert d["codigo"] == "distancia" and d["motivo"] and d["motivos"]


def test_viables_ordenados_por_puntaje_y_en_rango():
    v = motor.evaluar(_entrada(80))["viables"]
    p = [x["puntaje"] for x in v]
    assert p == sorted(p, reverse=True) and all(0 <= x <= 100 for x in p)


def test_pesos_ajustables_cambian_el_ranking():
    base = _entrada(80)
    solo_costo = dict(base, pesos={"costo": 1, "margen": 0, "fiabilidad": 0})
    solo_fiab = dict(base, pesos={"costo": 0, "margen": 0, "fiabilidad": 1})
    assert motor.evaluar(solo_costo)["recomendado"] == "utp_cat5e"
    assert motor.evaluar(solo_fiab)["recomendado"] in ("fibra_om3", "fibra_os2")


def test_pesos_se_normalizan():
    r = motor.evaluar(dict(_entrada(80), pesos={"costo": 2, "margen": 1, "fiabilidad": 1}))
    assert sum(r["pesos_usados"].values()) == pytest.approx(1.0, abs=0.01)


def test_desglose_de_costo_suma_el_total():
    for v in motor.evaluar(_entrada(250))["viables"]:
        assert v["costo_mxn"] == pytest.approx(sum(v["costo_desglose"].values()), abs=0.01)


def test_entrada_invalida():
    with pytest.raises(ValueError):
        motor.evaluar(_entrada(0))
    with pytest.raises(ValueError):
        motor.evaluar(dict(_entrada(80), pesos={"costo": 0, "margen": 0, "fiabilidad": 0}))
    with pytest.raises(ValueError):
        motor.evaluar(_entrada(80, pcs=-1))


def test_costo_y_capacidad_de_os2_en_nave():
    v = _por_id(motor.evaluar(_entrada(250))["viables"], "fibra_os2")
    assert v["capacidad_mbps"] == 1000
    c = motor.MEDIOS["fibra_os2"]["costo"]  # el precio sale del catálogo, no está fijo en la prueba
    assert v["costo_mxn"] == pytest.approx(c["equipo_mxn"] + 250 * c["por_metro_mxn"])
    assert _por_id(motor.evaluar(_entrada(250, pcs=250))["descartados"], "fibra_os2")["codigo"] == "velocidad"


@pytest.mark.parametrize("distancia,tasa", [(400, 93), (401, 87), (800, 75), (1000, 55)])
def test_coaxiales_con_el_kit_presupuestado(distancia, tasa):
    viables = motor.evaluar(_entrada(distancia))["viables"]
    for medio in ("coax_rg59", "coax_rg6"):
        v = _por_id(viables, medio)
        assert v["capacidad_mbps"] == tasa
        assert v["costo_desglose"]["equipo_mxn"] == motor.MEDIOS[medio]["costo"]["equipo_mxn"]


def test_microondas_compara_un_sentido_y_adapta_el_modo():
    cerca, lejos = [_por_id(motor.evaluar(_entrada(d))["viables"], "microondas_24ghz")
                    for d in (500, 13000)]
    assert cerca["capacidad_mbps"] == 750
    assert lejos["capacidad_mbps"] == lejos["detalle_enlace"]["agregada_mbps"] / 2 < 750


def test_pesos_y_barras_reproducen_el_puntaje():
    r = motor.evaluar(dict(_entrada(80), pesos=dict(costo=1, margen=1, fiabilidad=1)))
    assert sum(r["pesos_usados"].values()) == pytest.approx(1)
    for v in r["viables"]:
        assert round(sum(v["aportes"].values()), 1) == v["puntaje"] <= 100


def test_sin_demanda_no_se_recomienda_comprar_un_enlace():
    assert motor.evaluar(_entrada(100, pcs=0))["recomendado"] is None

def test_perfil_wifi_se_limita_a_la_distancia_con_evidencia():
    wifi = _por_id(motor.evaluar(_entrada(10))["viables"], "wifi6")
    assert wifi["capacidad_mbps"] == 97 * 8
    fuera = _por_id(motor.evaluar(_entrada(11))["descartados"], "wifi6")
    assert "medición" in fuera["motivo"]


# ------------------------------------------------------- capacidad_a_distancia
# Función nueva: la usa la pestaña Laboratorio para graficar capacidad contra distancia.
@pytest.mark.parametrize("medio,distancia,esperado", [
    ("utp_cat5e", 100, 1000), ("utp_cat5e", 101, 0),
    ("utp_cat6", 55, 10000), ("utp_cat6", 56, 1000),
    ("fibra_om3", 550, 1000), ("fibra_om3", 551, 0),
    ("coax_rg59", 1000, 55), ("coax_rg59", 1001, 0),
])
def test_capacidad_a_distancia_guiados_en_el_borde(medio, distancia, esperado):
    assert motor.capacidad_a_distancia(medio, distancia) == esperado


def test_capacidad_a_distancia_wifi6_sin_medicion_devuelve_none():
    assert motor.capacidad_a_distancia("wifi6", 10) == 776
    assert motor.capacidad_a_distancia("wifi6", 11) is None  # falta medición: no es lo mismo que 0


def test_capacidad_a_distancia_radioenlace_baja_con_la_distancia():
    cerca = motor.capacidad_a_distancia("radio_5ghz", 1000)
    lejos = motor.capacidad_a_distancia("radio_5ghz", 20000)
    assert cerca == 225 and 0 < lejos < cerca


def test_capacidad_a_distancia_microondas_corta_en_13_km():
    assert motor.capacidad_a_distancia("microondas_24ghz", 13000) > 0
    assert motor.capacidad_a_distancia("microondas_24ghz", 13001) == 0


def test_capacidad_a_distancia_rechaza_un_medio_inexistente():
    with pytest.raises(KeyError):
        motor.capacidad_a_distancia("no_existe", 10)


# ------------------------------------------------------------------ catálogo
def test_todos_los_medios_tienen_velocidad_de_propagacion_valida():
    for m in motor._D["medios"]:
        c = m["propagacion"]["fraccion_c"]
        assert 0 < c <= 1, m["id"]
        assert m["propagacion"]["tipo_dato"], m["id"]


def test_velocidad_de_propagacion_de_la_fibra_os2_sale_del_indice_de_grupo():
    # SMF-28 a 1310 nm: índice de grupo 1.4677 -> v/c = 1/1.4677
    assert motor.MEDIOS["fibra_os2"]["propagacion"]["fraccion_c"] == pytest.approx(1 / 1.4677, rel=1e-6)


def test_los_precios_del_catalogo_son_validos_y_cada_medio_cuesta_algo():
    for m in motor._D["medios"]:
        c = m["costo"]
        assert c["por_metro_mxn"] >= 0 and c["equipo_mxn"] >= 0, m["id"]
        assert c["por_metro_mxn"] + c["equipo_mxn"] > 0, m["id"]
