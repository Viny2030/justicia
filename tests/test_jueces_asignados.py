"""
El padrón de magistrados es solo federal y nacional: nunca se le puede atribuir
a un juez un juzgado provincial, ni uno que solo comparte número o provincia.
"""
import json
import os
import sys

import pytest

RAIZ = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, RAIZ)

import scraper_juzgados_nacional as s  # noqa: E402


@pytest.fixture
def padron(tmp_path, monkeypatch):
    cargos = [("Juzgado Federal de Primera Instancia Nº 1 de Salta", "Salta", "FEDERAL, Jueza"),
              ("Juzgado Federal de Primera Instancia Nº 2 de La Plata", "Buenos Aires", "PLATA, Juez"),
              ("Sala I", "Salta", "UNO, Juez"), ("Sala I", "Buenos Aires", "DOS, Jueza")]
    (tmp_path / "magistrados.json").write_text(json.dumps(
        [{"organo_nombre": o, "provincia": p, "nombre_completo": n, "fecha_jura": "2015-01-01"} for o, p, n in cargos]),
        encoding="utf-8")
    monkeypatch.setattr(s, "ROOT", tmp_path)
    return s.cargar_magistrados()


@pytest.mark.parametrize("organismo", [
    "Buenos Aires | Juzgado 1",            # mismo número que el de Salta
    "Buenos Aires | Juzgado 2",            # misma provincia y número que el de La Plata
    "Juzgados Federales | Secretaría 1",
    "Sala I",                              # nombre repetido: no se sabe cuál
])
def test_no_asigna_un_juez_ajeno(padron, organismo):
    assert s.buscar_magistrado(organismo, padron) == s.SIN_JUEZ


def test_asigna_si_el_nombre_completo_coincide(padron):
    r = s.buscar_magistrado("Juzgado Federal de Primera Instancia Nº 1 de SALTA", padron)
    assert (r["magistrado"], r["vacante"]) == ("FEDERAL, Jueza", False)


def test_sin_juez_no_es_vacante_ni_activo():
    assert s.SIN_JUEZ["vacante"] is None and s.SIN_JUEZ["en_licencia"] is None


def test_archivo_publicado_sin_jueces_ajenos():
    """Sobre el juzgados_nacional.json que sirve el sitio: cada titular sale del
    padrón federal o, con la misma ciudad y número, de una guía provincial."""
    with open(os.path.join(RAIZ, "juzgados_nacional.json"), encoding="utf-8") as f:
        filas = json.load(f)
    with open(os.path.join(RAIZ, "magistrados.json"), encoding="utf-8") as f:
        organos = {m["organo_nombre"].strip().lower() for m in json.load(f)}
    guia = s.cargar_jueces_provinciales()
    ajenos = [r["juzgado"] for r in filas if r.get("magistrado")
              and (s.buscar_juez_provincial(r["juzgado"], guia) or {}).get("magistrado") != r["magistrado"]
              and s.ORGANOS_PJN.get(r["juzgado"].lower(), r["juzgado"].strip().lower()) not in organos]
    assert ajenos == []
