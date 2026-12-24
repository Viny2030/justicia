"""Titulares de Santa Fe y Chaco, desde sus guías oficiales. Sin titular claro,
no hay entrada."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import scraper_jueces_sf_chaco as g  # noqa: E402


def _sf(titulo, etiqueta, nombre):
    return f"<p>{titulo}</p><p>Balcarce 1651</p><p><u>{etiqueta}</u>: {nombre}</p><p>Secretario: Dr. OTRO</p><p>------</p>"


def test_santa_fe_solo_civiles_y_extracontractuales_de_la_capital():
    html = ("<p>JUZGADOS DE PRIMERA INSTANCIA DE DISTRITO EN LO CIVIL Y COMERCIAL</p>"
            + _sf("Juzgado Civil y Comercial N° 12.", "Juez", "DR. FABIAN  PEREZ.")
            + _sf("SEGUNDA NOMINACION", "Jueza", "Dra. Ana Gómez")
            + _sf("Juzgado Civil y Comercial Nro. 3", "Jueza", "Juez a cargo")
            + _sf("Juzgado Civil y Comercial Nro. 4", "Juez (S)", "Dr. Suplente")
            + "<p>JUZGADOS UNIPERSONALES DE RESPONSABILIDAD EXTRACONTRACTUAL</p>"
            + _sf("JUZGADO UNIPERSONAL DE RESPONSABILIDAD EXTRACONTRACTUAL N° 1", "Juez", "Dr. Ex Uno")
            + "<p>JUZGADOS UNIPERSONALES DE FAMILIA</p>"
            + _sf("JUZGADO UNIPERSONAL DE FAMILIA N° 5", "Juez", "Dr. Familia")
            + "<p>JUZGADOS DE PRIMERA INSTANCIA DE DISTRITO EN LO CIVIL Y COMERCIAL</p>"
            + _sf("Juzgado Civil y Comercial N° 7", "Juez", "Dr. Otra Ciudad"))
    assert {k: v["magistrado"] for k, v in g.extraer_santafe(html, "rosario").items()} == {
        "santa fe | rosario | distrito | juzgado 12": "FABIAN PEREZ",
        "santa fe | rosario | distrito | juzgado 2": "Ana Gómez",
        "santa fe | rosario | extracontractual | juzgado 1": "Ex Uno",
    }


def test_chaco_cruza_por_localidad_y_numero():
    datos = "<b>Localidad: </b>PRESIDENCIA ROQUE SÁENZ PEÑA<b> - Dpto: </b>X"
    cargos = "<b>JUEZ: </b><br/><span><i>JUEZ 1RA. INSTANCIA - PEREZ ANA MARIA</i></span><hr/>"
    assert g.fila_chaco("JUZGADO CIVIL Y COMERCIAL Nº 2", datos, cargos) == (
        "chaco | pcia. roque saenz pena | juzgado pcia. roque saenz pena - 2",
        {"magistrado": "PEREZ ANA MARIA", "en_licencia": False})
    assert g.fila_chaco("JUZGADO CIVIL Y COMERCIAL Nº 2", datos, "<b>SECRETARIO: </b>") is None


def test_santa_fe_undecima_nominacion_y_encabezado_mal_escrito():
    html = ("<p>JUZGADOS DE PRIMERA INSTANCIA DE DISTRITO EN LO CIVIL Y COMERCIAL</p>"
            + _sf("DECIMO PRIMERA NOMINACION", "Jueza", "Dra. Once")
            + "<p>JUZGADOS UNIPERSONALES DE RESPONSABILIDAD EXTRACONTRACTUAL</p>"
            + _sf("JUZGADOS UNIPERSONAL DE RESPONSABILIDAD EXTRACONTRACTUAL N° 5", "Juez", "Dr. Cinco")
            + _sf("JUZGADO UNIPERSONAL DE RESPONSABILIDAD EXTRACONTRACTUAL N° 6", "Juez", "Dra. Seis"))
    assert {k: v["magistrado"] for k, v in g.extraer_santafe(html, "rosario").items()} == {
        "santa fe | rosario | distrito | juzgado 11": "Once",
        "santa fe | rosario | extracontractual | juzgado 5": "Cinco",
        "santa fe | rosario | extracontractual | juzgado 6": "Seis",
    }


def test_chaco_juzgado_unico_de_su_localidad_no_lleva_numero():
    datos = "<b>Localidad: </b>JUAN JOSE CASTELLI<b> - Dpto: </b>X"
    cargos = "<b>JUEZ: </b><br/><i>JUEZ 1RA. INSTANCIA - PEREZ ANA</i>"
    assert g.fila_chaco("JUZGADO CIVIL, COMERCIAL Y LABORAL", datos, cargos)[0] == (
        "chaco | juan jose castelli | juzgado juan jose castelli - 1")
