"""Titulares de los juzgados civiles de Buenos Aires: salen de la Guía Judicial de
la SCBA y se cruzan solo por ciudad de asiento y número exactos."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import scraper_jueces_pba as pba  # noqa: E402
import scraper_juzgados_nacional as s  # noqa: E402


def _juzgado(nombre, asiento, *cargos):
    filas = "".join(f'<tr ><td style="x" ><p><b>{c}:</b>{n}</td></tr>' for c, n in cargos)
    return (f"<tr><td>{nombre}</td><td>Civil y Comercial</td><td></td><td></td>"
            f"<td>{asiento}</td><td>x</td><td>x</td></tr>{filas}")


def test_toma_solo_al_juez_de_cada_juzgado():
    html = (_juzgado("Juzgado en lo Civil y Comercial Nº  8 - Avellaneda", "AVELLANEDA",
                     ("Juez", "Dr. Pablo  Uno"), ("Secretario", "Dr. Otro"))
            + _juzgado("Juzgado en lo Civil y Comercial N° 1 - Azul", "TANDIL",
                       ("Secretaria", "Dra. Nadie"))
            + _juzgado("Juzgado en lo Civil y Comercial N° 2", "SAN NICOLÁS DE LOS ARROYOS",
                       ("Jueza", "Dra. Ana Dos - licencia")))
    assert pba.extraer(html) == {
        "buenos aires | avellaneda | juzgado 8": {"magistrado": "Pablo Uno", "en_licencia": False},
        "buenos aires | san nicolas | juzgado 2": {"magistrado": "Ana Dos", "en_licencia": True},
    }


def test_el_cruce_ignora_tildes_y_no_adivina():
    guia = {"buenos aires | junin | juzgado 2": {"magistrado": "X", "en_licencia": False}}
    assert s.buscar_juez_provincial("Buenos Aires | Junín | Juzgado 2", guia)["magistrado"] == "X"
    assert s.buscar_juez_provincial("Buenos Aires | Junin | Juzgado 3", guia) is None
    assert s.buscar_juez_provincial("Santa Fe | Junin | Juzgado 2", guia) is None
