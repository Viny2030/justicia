"""Ubicación de los juzgados provinciales con la API Georef (datos.gob.ar).

    python georef.py    # regenera georef_localidades.json

El panel lee solo el JSON: no consulta la API al cargar. Regenerarlo cuando
aparezcan ciudades nuevas en juzgados_nacional.json.
"""
import json
import unicodedata
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SALIDA = ROOT / "georef_localidades.json"
API = "https://apis.datos.gob.ar/georef/api"
FUENTE = "Georef Argentina (datos.gob.ar)"


# Nombres que usa la estadística judicial y no existen así en Georef.
# Los distritos y las circunscripciones van a su ciudad de asiento.
ALIAS = {
    ("Buenos Aires", "San Martin"): "General San Martín",
    ("Buenos Aires", "Moreno-General Rodriguez"): "Moreno",
    ("Chaco", "Gral. San Martín"): "General José de San Martín",
    ("Chaco", "Pcia. Roque Sáenz Peña"): "Presidencia Roque Sáenz Peña",
    ("Tierra Del Fuego", "Norte"): "Río Grande",
    ("Tierra Del Fuego", "Sur"): "Ushuaia",
}


def _clave(texto: str) -> str:
    sin = unicodedata.normalize("NFD", texto or "")
    return " ".join("".join(c for c in sin if unicodedata.category(c) != "Mn").lower().split())


# Los federales traen solo la ciudad: la provincia se completa acá.
FEDERALES = {
    "Caleta Olivia": "Santa Cruz", "Comodoro Rivadavia": "Chubut", "Esquel": "Chubut",
    "Rawson": "Chubut", "Río Gallegos": "Santa Cruz", "Río Grande": "Tierra Del Fuego",
    "Ushuaia": "Tierra Del Fuego",
}


def partes(juzgado: str):
    """(provincia, ciudad) según el nombre del juzgado; None si no trae provincia.

    'Provincia | Ciudad | [fuero |] Juzgado N'. En 'San Juan | Juzgado Civil'
    no hay ciudad y queda vacía: no se la supone.
    """
    p = [x.strip() for x in (juzgado or "").split("|")]
    if len(p) < 2 or not p[0] or not p[1]:
        return None
    if p[0] == "Juzgados Federales":
        ciudad = p[1].split(" N°")[0]
        return (FEDERALES[ciudad], ciudad) if ciudad in FEDERALES else None
    return (p[0], "") if len(p) == 2 else (p[0], p[1])


def cargar() -> dict:
    if not SALIDA.exists():
        return {}
    return json.loads(SALIDA.read_text(encoding="utf-8"))["localidades"]


def ubicar(fila: dict, tabla: dict) -> dict:
    """Devuelve la fila con provincia, localidad y, si Georef la resolvió, departamento y coordenadas."""
    par = partes(fila.get("juzgado", ""))
    if not par:
        return fila
    dato = tabla.get(f"{_clave(par[0])}|{_clave(par[1])}", {})
    return {**fila, "provincia": par[0], "localidad": par[1],
            "departamento": dato.get("departamento", ""),
            "lat": dato.get("lat"), "lon": dato.get("lon")}


def _consultar(recurso: str, pares: list) -> list:
    consultas = [{"nombre": c, "provincia": p, "max": 10} for p, c in pares]
    pedido = urllib.request.Request(
        f"{API}/{recurso}", data=json.dumps({recurso: consultas}).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "monitor-judicial"})
    with urllib.request.urlopen(pedido, timeout=60) as r:
        return [x[recurso] for x in json.load(r)["resultados"]]


def elegir(provincia: str, ciudad: str, candidatos: list):
    """Nombre idéntico (sin mirar tildes), provincia correcta y un único departamento: ante la duda, nada.

    Al pedir "Buenos Aires", Georef también devuelve la Ciudad Autónoma: por eso
    se compara el comienzo del nombre de la provincia (Tierra del Fuego trae más texto).
    """
    iguales = [c for c in candidatos if _clave(c["nombre"]) == _clave(ciudad)
               and _clave(c["provincia"]["nombre"]).startswith(_clave(provincia))]
    deptos = {(c.get("departamento") or {}).get("nombre") for c in iguales}
    if not iguales or len(deptos) != 1:
        return None
    c = iguales[0]
    return {"departamento": deptos.pop() or "", "lat": round(c["centroide"]["lat"], 4),
            "lon": round(c["centroide"]["lon"], 4)}


def generar() -> None:
    filas = json.loads((ROOT / "juzgados_nacional.json").read_text(encoding="utf-8"))
    pendientes = sorted({p for f in filas if (p := partes(f.get("juzgado", ""))) and p[1]})
    total, tabla = len(pendientes), {}
    # Primero localidades; lo que no salga se prueba como departamento (ciudad cabecera).
    for recurso in ("localidades", "departamentos"):
        faltan = []
        buscados = [(p, ALIAS.get((p, c), c)) for p, c in pendientes]
        for (prov, ciudad), (_, nombre), candidatos in zip(pendientes, buscados, _consultar(recurso, buscados)):
            if recurso == "departamentos":
                candidatos = [{**c, "departamento": c} for c in candidatos]
            dato = elegir(prov, nombre, candidatos)
            if dato:
                tabla[f"{_clave(prov)}|{_clave(ciudad)}"] = dato
            else:
                faltan.append((prov, ciudad))
        pendientes = faltan
        if not pendientes:
            break
    SALIDA.write_text(json.dumps(
        {"fuente": FUENTE, "consultado": date.today().isoformat(), "localidades": tabla},
        ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    print(f"{len(tabla)} de {total} ciudades ubicadas. Sin ubicar: {pendientes}")


if __name__ == "__main__":
    generar()
