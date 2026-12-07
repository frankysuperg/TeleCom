"""Valida medios.json: campos obligatorios, fuentes existentes y avisos de datos por verificar."""
import json, sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="backslashreplace")
D = json.load(open("medios.json", encoding="utf-8")); errores = []
OBL = ["id","nombre","tipo","tema","vulnerabilidad_emi","inmune_emi","costo","atenuacion","fuentes_costo","confianza"]
for m in D["medios"]:
    for k in OBL:
        if k not in m: errores.append(f"{m.get('id')}: falta {k}")
    for f in m.get("fuentes_costo", []) + m.get("fuentes_velocidad", []) + m["atenuacion"].get("fuentes", []):
        if f not in D["fuentes"]: errores.append(f"{m['id']}: fuente inexistente {f}")
    if m["tipo"] == "guiado" and not m.get("velocidad_por_distancia"): errores.append(f"{m['id']}: sin velocidad_por_distancia")
    if m["confianza"] != "alta" or m.get("verificar"): print(f"AVISO: {m['id']} (confianza {m['confianza']}):", "; ".join(m.get("verificar", [])) or "revisar")
print("OK" if not errores else "\n".join(errores)); sys.exit(1 if errores else 0)
