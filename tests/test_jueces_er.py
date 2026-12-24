"""Titulares civiles de Entre Ríos: solo la sección civil de cada jurisdicción."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import scraper_jueces_er as er  # noqa: E402


def test_juzgados_numerados_solo_de_la_seccion_civil():
    html = ("<p>JUZGADOS EN LO CIVIL Y COMERCIA<span>L</span></p>"
            "<p>JUZGADO N° 1</p><p>Juez: Dr. Juan  Uno</p>"
            "<p>JUZGADO N° 7</p><p>Jueza: Dr. Martín Siete</p>"
            "<p>JUZGADOS DEL TRABAJO</p><p>JUZGADO N° 2</p><p>Juez: Dr. Laboral</p>")
    assert {k: v["magistrado"] for k, v in er.extraer(html, "paraná").items()} == {
        "entre rios | parana | juzgado 1": "Juan Uno",
        "entre rios | parana | juzgado 7": "Martín Siete",
    }


def test_juzgado_unico_partido_por_etiquetas_y_juez_vacio():
    unico = "<p><b>J</b><span>UZGADO CIVIL Y COMERCIAL</span></p><p>Juez: Dr. Solo</p>"
    assert er.extraer(unico, "diamante") == {
        "entre rios | diamante | juzgado 1": {"magistrado": "Solo", "en_licencia": False}}
    assert er.extraer("<p>JUZGADO CIVIL Y COMERCIAL</p><p>Juez: </p><p>JUZGADO DE FAMILIA</p>"
                      "<p>Juez: Dr. Familia</p>", "federal") == {}


def test_juez_civil_en_el_encabezado_sin_la_palabra_juzgado():
    html = ("<p>Jueza Civil y Comercial N° 1</p><p>Mail: x@y</p>"
            "<p>JUEZ CIVIL Y COMERCIAL N°2</p><p>Dr. Mariano Dos</p>")
    assert {k: v["magistrado"] for k, v in er.extraer(html, "chajari").items()} == {
        "entre rios | chajari | juzgado 2": "Mariano Dos"}
