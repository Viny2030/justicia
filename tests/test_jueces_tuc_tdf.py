"""Titulares de Tucumán y Tierra del Fuego, desde sus guías oficiales."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import scraper_jueces_tuc_tdf as g  # noqa: E402


def _persona(nombre, cargo, oficina):
    return f"<h4>{nombre}</h4><p>{cargo}</p><p><i></i> {oficina}</p><p>Pje. 450</p>"


def test_tucuman_solo_el_juez_del_juzgado_civil():
    html = (_persona("Dra. GALLEGOS, ANDREA", "Secretario", "Juzgado en lo Civil y Comercial Común I")
            + _persona("Dr. YANE MANA, PEDRO", "Juez", "Juzgado en lo Civil y Comercial Común XIV")
            + _persona("Dra. SOSA, EVA", "Juez De Ia. Instancia", "Juzgado en lo Civil en Documentos y Locaciones IV"))
    assert {k: v["magistrado"] for k, v in g.extraer_tucuman(html, "capital").items()} == {
        "tucuman | capital | juzgado civil y com 14": "PEDRO YANE MANA",
        "tucuman | capital | juzgado doc y loc 4": "EVA SOSA",
    }


def test_tierra_del_fuego_civil_por_distrito():
    html = ("<p>Juzgado de Primera Instancia de Familia y Minoridad 1</p><p>Juez: </p><p>Dr. Familia</p>"
            "<p>Juzgado de Primera Instancia en lo Civil y Comercial Nº 2</p><p>Tel:</p>"
            "<p>Juez: </p><p>Dr. Pablo  Bozzi</p><p>Secretario: </p><p>Dr. Otro</p>"
            "<p>Juzgado de Primera Instancia en lo Civil y Comercial 1</p><p>Juez: Dra. En Linea</p>"
            "<p>Juzgado Electoral</p><p>Juez: </p><p>Dr. Electoral</p>")
    assert g.extraer_tdf(html, "norte", "djn") == {
        "tierra del fuego | norte | juzgado djn2": {"magistrado": "Pablo Bozzi", "en_licencia": False},
        "tierra del fuego | norte | juzgado djn1": {"magistrado": "En Linea", "en_licencia": False}}
