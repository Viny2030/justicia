"""Titulares de San Juan, desde la Guía Judicial en PDF."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import scraper_jueces_sj as sj  # noqa: E402
import scraper_juzgados_nacional as s  # noqa: E402


def test_juez_inmediato_al_encabezado_del_juzgado():
    lineas = [
        "PRIMER JUZGADO CIVIL - juzciv 1 -sjn@jussanjuan.gov.ar", "JUEZ", "DR. ROLLAN, HÉCTOR RAFAEL",
        "DÉCIMO PRIMER JUZGADO CIVIL - juzci v 11- sjn@jussanjuan.gov.ar", "JUEZA", "DRA. PAZ, ANA",
        "SEGUNDO JUZGADO LABORAL - juzlab 2", "Calle Mitre - Teléfono", "JUEZ", "DR. LAB, LUIS",
        "JUZGADO COMERCIAL ESPECIAL", "Calle Mitre", "JUEZ", "DR. COM, JAVIER A.",
        "CONTENCIOSO ADMINISTRATIVO", "Anexo", "JUEZ", "DRA. ADM, ADA",
        "TERCER JUZGADO CIVIL - x", "SECRETARIA", "DRA. NO, ES JUEZA",
        "PRIMER JUZGADO DE LA NIÑEZ Y ADOLESCENCIA", "JUEZ", "DR. MENOR, JORGE",
    ]
    r = sj.extraer(lineas)
    assert {k: v["magistrado"] for k, v in r.items()} == {
        "san juan | juzgado civil - 1": "HÉCTOR RAFAEL ROLLAN",
        "san juan | juzgado civil - 11": "ANA PAZ",
        "san juan | juzgado laboral - 2": "LUIS LAB",
        "san juan | juzgado especial - comercial especial": "JAVIER A. COM",
        "san juan | juzgado administrativo - contencioso": "ADA ADM",
    }
    assert s.buscar_juez_provincial("San Juan | Juzgado Civil - 11°", r)["magistrado"] == "ANA PAZ"
