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
    assert cerca["capacidad_mbps"] == pytest.approx(300)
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