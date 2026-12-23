"""
Las causas y la mora salen solo de filas que son causas, y el titular federal
solo de una equivalencia exacta con el padrón. Donde no hay dato, va None.
"""
import json
import os
import sys

import pytest

RAIZ = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, RAIZ)

import scraper_juzgados_nacional as s  # noqa: E402


def _oralidad(tmp_path, monkeypatch, filas):
    (tmp_path / "x_oralidad-en-los-procesos-civiles_a.json").write_text(json.dumps(filas), encoding="utf-8")
    monkeypatch.setattr(s, "DATOS_JUS", tmp_path)
    return s.procesar_oralidad()


def _causa(**extra):
    return {"provincia_nombre": "Santa Fe", "juzgado_numero": "1", "causa_id": "7",
            "causa_fecha_ingreso": "2018-01-01", **extra}


def test_las_encuestas_no_son_causas(tmp_path, monkeypatch):
    encuesta = {"provincia_nombre": "Entre Ríos", "juzgado_numero": "San Salvador",
                "encuesta_pregunta": "¿Cómo lo trataron?", "cantidad": "17"}
    r = _oralidad(tmp_path, monkeypatch, [encuesta, _causa()])
    assert list(r) == ["Santa Fe | Juzgado 1"]


def test_fecha_de_finalizacion_sin_tilde_tambien_cuenta(tmp_path, monkeypatch):
    filas = [_causa(proceso_finalizacion_fecha="2018-03-01"),
             _causa(causa_fecha_ingreso="2022-01-01")]
    r = _oralidad(tmp_path, monkeypatch, filas)["Santa Fe | Juzgado 1"]
    assert (r["resueltas"], r["mora_2anios"]) == (1, 0)


def test_sin_fechas_la_mora_no_se_conoce(tmp_path, monkeypatch):
    r = _oralidad(tmp_path, monkeypatch, [_causa(causa_fecha_ingreso="")])["Santa Fe | Juzgado 1"]
    assert r["mora_2anios"] is None and r["pct_mora"] is None


def test_mismo_numero_en_otra_ciudad_es_otro_juzgado(tmp_path, monkeypatch):
    filas = [_causa(localidad_nombre="ROSARIO"), _causa(localidad_nombre="SANTA FE"),
             _causa(localidad_nombre="Santa Fe")]
    r = _oralidad(tmp_path, monkeypatch, filas)
    assert {k: v["total_causas"] for k, v in r.items()} == {
        "Santa Fe | Rosario | Juzgado 1": 1, "Santa Fe | Santa Fe | Juzgado 1": 2}


def test_mismo_numero_y_ciudad_pero_otro_tipo_es_otro_juzgado(tmp_path, monkeypatch):
    filas = [_causa(localidad_nombre="ROSARIO", juzgado_tipo="Circuito"),
             _causa(localidad_nombre="ROSARIO", juzgado_tipo="Distrito")]
    r = _oralidad(tmp_path, monkeypatch, filas)
    assert sorted(r) == ["Santa Fe | Rosario | Circuito | Juzgado 1",
                         "Santa Fe | Rosario | Distrito | Juzgado 1"]


def test_con_menos_de_diez_causas_no_se_calcula_riesgo():
    fila = {"total_causas_oral": 9, "pct_mora": 100.0, "clearance_rate": 0.1,
            "disposition_time": 2000, "muestra_insuficiente": s.es_muestra_insuficiente(9, {})}
    assert s.calcular_ira(fila) == (0.0, "⚪")


@pytest.mark.parametrize("causas, pjn", [(10, {}), (0, {}), (3, {"pendientes_cierre": 40})])
def test_el_resto_conserva_su_riesgo(causas, pjn):
    assert not s.es_muestra_insuficiente(causas, pjn)


@pytest.mark.parametrize("fila, organo", sorted(s.ORGANOS_PJN.items()))
def test_cada_equivalencia_existe_una_sola_vez_en_el_padron(fila, organo):
    with open(os.path.join(RAIZ, "magistrados.json"), encoding="utf-8") as f:
        nombres = [m["organo_nombre"].strip().lower() for m in json.load(f)]
    assert nombres.count(organo) == 1


def test_fila_federal_toma_el_titular_de_su_organo():
    mags = {"juzgado federal de primera instancia n° 2 de rawson": {"magistrado": "DOS"}}
    assert s.buscar_magistrado("Juzgados Federales | Rawson N° 2", mags)["magistrado"] == "DOS"
    assert s.buscar_magistrado("Juzgados Federales", mags) == s.SIN_JUEZ


def test_archivo_publicado_no_tiene_mora_sin_causas():
    with open(os.path.join(RAIZ, "juzgados_nacional.json"), encoding="utf-8") as f:
        filas = json.load(f)
    assert [r["juzgado"] for r in filas
            if not r["total_causas_oral"] and (r["mora_2anios"] is not None or r["pct_mora"] is not None)] == []
