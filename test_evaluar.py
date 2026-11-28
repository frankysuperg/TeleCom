"""Pruebas con casos conocidos. Para probar el motor real:  MOTOR=motor pytest -v
(el módulo debe exponer evaluar(entrada)). Por defecto usa evaluador_referencia."""
import importlib, json, math, os
import pytest
_mod = importlib.import_module(os.environ.get("MOTOR", "evaluador_referencia"))
evaluar = _mod.evaluar
ESC = json.load(open(os.path.join(os.path.dirname(__file__), "escenarios.json"), encoding="utf-8"))

def ids(lista): return [x["id"] for x in lista]

def test_oficina_sobrevive_utp_y_gana_cobre_barato():
    r = evaluar(ESC["oficina_pequena"]["entrada"])
    assert r["viables"][0]["id"] in ("utp_cat5e", "utp_cat6")
    assert {"wifi6", "radio_5ghz", "microondas_24ghz", "coax_rg59"} <= set(ids(r["descartados"]))

def test_nave_emi_descarta_utp_y_recomienda_fibra():
    r = evaluar(ESC["nave_industrial_emi"]["entrada"])
    assert not {"utp_cat5e", "utp_cat6", "utp_cat6a", "wifi6"} & set(ids(r["viables"]))
    assert ids(r["viables"])[0] in ("fibra_om3", "fibra_os2")

def test_rural_solo_inalambricos_y_radio_mas_barato():
    r = evaluar(ESC["enlace_rural_5km"]["entrada"])
    assert set(ids(r["viables"])) == {"radio_5ghz", "microondas_24ghz"}
    assert ids(r["viables"])[0] == "radio_5ghz"

def test_sin_solucion_devuelve_lista_vacia_con_motivos():
    r = evaluar(ESC["sin_solucion"]["entrada"])
    assert r["viables"] == [] and len(r["descartados"]) == 10
    assert all(d["motivo"] for d in r["descartados"])

def _entrada(d):
    return {"dispositivos": {"pcs": 5, "camaras_ip": 0, "videollamadas": 0, "servidores": 0}, "distancia_m": d,
            "condiciones": {"alta_emi": False, "se_puede_cablear": True, "linea_de_vista": False, "priorizar_presupuesto": True}}

def test_limite_100m_utp():
    assert "utp_cat5e" in ids(evaluar(_entrada(100))["viables"])
    assert "utp_cat5e" in ids(evaluar(_entrada(101))["descartados"])

def test_ancho_de_banda_oficina():
    # (12*5 + 4*4 + 3*3.8 + 1*100) * 0.7 * 1.25 = 164.0
    assert evaluar(ESC["oficina_pequena"]["entrada"])["ancho_banda_requerido_mbps"] == pytest.approx(164.0, abs=0.1)

def test_formulas_fspl():
    fspl = getattr(_mod, "fspl_db", None)
    if fspl is None: pytest.skip("el módulo no expone fspl_db")
    assert fspl(1, 5800) == pytest.approx(107.71, abs=0.05)
    assert fspl(5, 24100) == pytest.approx(134.06, abs=0.05)
