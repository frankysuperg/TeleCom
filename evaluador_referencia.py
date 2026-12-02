"""Compatibilidad con el evaluador inicial. Las reglas vigentes residen en motor."""
from motor import ancho_banda_requerido as _ancho_con_desglose
from motor import evaluar, fspl_db


def ancho_banda_requerido(disp):
    total, _ = _ancho_con_desglose(disp)
    return total
