import json
from pathlib import Path

import georef

ROOT = Path(georef.__file__).resolve().parent


def _cand(nombre, depto, prov):
    return {"nombre": nombre, "departamento": {"nombre": depto}, "provincia": {"nombre": prov},
            "centroide": {"lat": -34.0, "lon": -60.0}}


def test_elegir_descarta_otra_provincia_y_homonimos():
    caba = _cand("San Nicolás", "Comuna 1", "Ciudad Autónoma de Buenos Aires")
    pba = _cand("San Nicolás", "San Nicolás", "Buenos Aires")
    assert georef.elegir("Buenos Aires", "San Nicolas", [caba, pba])["departamento"] == "San Nicolás"
    assert georef.elegir("Buenos Aires", "San Nicolas", [caba]) is None
    otro = _cand("San Nicolás", "Otro", "Buenos Aires")
    assert georef.elegir("Buenos Aires", "San Nicolas", [pba, otro]) is None


def test_ubicar_no_inventa_datos():
    fila = {"juzgado": "Chaco | Ciudad Inexistente | Juzgado 1"}
    u = georef.ubicar(fila, {})
    assert (u["provincia"], u["localidad"], u["departamento"], u["lat"]) == ("Chaco", "Ciudad Inexistente", "", None)
    assert georef.ubicar({"juzgado": "Juzgado Federal 1"}, {}) == {"juzgado": "Juzgado Federal 1"}


def test_todas_las_ciudades_del_padron_estan_ubicadas():
    filas = json.loads((ROOT / "juzgados_nacional.json").read_text(encoding="utf-8"))
    tabla = georef.cargar()
    sin = [f["juzgado"] for f in filas if (georef.partes(f["juzgado"]) or ("", ""))[1] and not georef.ubicar(f, tabla)["departamento"]]
    assert not sin, f"Correr python georef.py: {sin[:5]}"


def test_partes_segun_el_formato_del_nombre():
    assert georef.partes("Santa Fe | Rosario | Distrito | Juzgado 1") == ("Santa Fe", "Rosario")
    assert georef.partes("Juzgados Federales | Rawson N° 2") == ("Chubut", "Rawson")
    assert georef.partes("San Juan | Juzgado Laboral - 1°") == ("San Juan", "")
    assert georef.partes("Juzgados Federales") is None
