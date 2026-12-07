"""Formato portable de los parámetros de un escenario TeleCom."""
import json


def _campos(objeto, grupo, obligatorios, opcionales=()):
    if not isinstance(objeto, dict):
        raise ValueError(f"{grupo} debe ser un objeto JSON.")
    faltan = set(obligatorios) - objeto.keys()
    if faltan:
        raise ValueError(f"En {grupo} faltan: {', '.join(sorted(faltan))}.")
    if objeto.keys() - set(obligatorios) - set(opcionales):
        raise ValueError(f"Hay campos ajenos al simulador en {grupo}.")


def _entero(valor, nombre, minimo, maximo):
    if type(valor) is not int or not minimo <= valor <= maximo:
        raise ValueError(f"{nombre} debe ser un entero entre {minimo} y {maximo}.")


def _sin_duplicados(pares):
    objeto = dict(pares)
    if len(objeto) != len(pares):
        raise ValueError("El archivo contiene campos repetidos.")
    return objeto


def leer_escenario(datos):
    if len(datos) > 65536:
        raise ValueError("El archivo supera el límite de 64 KiB.")
    try:
        entrada = json.loads(datos.decode("utf-8-sig"), object_pairs_hook=_sin_duplicados)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("Selecciona un archivo JSON válido, guardado en UTF-8.") from exc
    _campos(entrada, "el escenario", ("dispositivos", "distancia_m", "condiciones"), ("pesos",))
    dispositivos = entrada["dispositivos"]
    _campos(dispositivos, "dispositivos", ("pcs", "camaras_ip", "videollamadas", "servidores"))
    for nombre, valor in dispositivos.items():
        _entero(valor, nombre, 0, 5000)
    _entero(entrada["distancia_m"], "La distancia en metros", 10, 20000)
    condiciones = entrada["condiciones"]
    _campos(condiciones, "condiciones", ("alta_emi", "se_puede_cablear", "linea_de_vista", "priorizar_presupuesto"))
    for nombre, valor in condiciones.items():
        if type(valor) is not bool:
            raise ValueError(f"{nombre} debe ser true o false.")
    if "pesos" in entrada:
        pesos = entrada["pesos"]
        _campos(pesos, "pesos", ("costo", "margen", "fiabilidad"))
        for nombre, valor in pesos.items():
            _entero(valor, nombre, 0, 100)
        if not any(pesos.values()):
            raise ValueError("Al menos un peso manual debe ser mayor que cero.")
    return entrada
