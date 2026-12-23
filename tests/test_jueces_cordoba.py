"""Titulares de Córdoba y Río Cuarto, desde la nómina oficial en PDF."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import scraper_jueces_cordoba as c  # noqa: E402
import scraper_juzgados_nacional as s  # noqa: E402

JUEZ = "JUEZ/A DE 1RA. INSTANCIA"


def test_el_juez_es_el_de_la_misma_linea_y_del_mismo_juzgado():
    lineas = [
        "JUZG 1A INST CIV COM 12A NOM (cid:10)",
        f"UNO, Ana {JUEZ}",
        "DOS, Luis SECRETARIO/A JUZGADO 1RA. INSTANCIA",
        "JUZG 1A INST CIV COM 15A NOM",
        "23 Of. de Personal,18/6/2026",
        "Nómina de Magistrados y Funcionarios",
        f"de TRES, Eva {JUEZ}",
        "JUZG 1A INST CIV COM 16A NOM",
        "JUZG DE FAMILIA 4A NOM.",
        f"FAMILIA, Juez {JUEZ}",
        "JUZG.1A INST.CIV.COM.FLIA.3A.NOM-SEC.5.-RIO CUARTO",
        f"CUATRO, Ada {JUEZ}",
        "JUZG.1A.INST.6A NOM.CIV.COM.FLIA.-RIO CUARTO",
        f"SEIS, Paz {JUEZ}",
        "JUZG 1A INST CIV COM5A NOM",
        f"CINCO, Sol {JUEZ}",
        "JUZG.1A INST.C/COMP.CIV.COM.FLIA.Y CONC.7A.NOM.-RIO CUARTO (cid:10)",
        f"SIETE, Teo {JUEZ}",
        "JUZG 1A INST CIV COM 2A NOM-VILLA MARIA",
        f"OTRA, Ciudad {JUEZ}",
    ]
    assert {k: v["magistrado"] for k, v in c.extraer(lineas).items()} == {
        "cordoba | cordoba | nom 12": "Ana UNO",
        "cordoba | cordoba | nom 15": "Eva de TRES",
        "cordoba | rio cuarto | nom 3": "Ada CUATRO",
        "cordoba | rio cuarto | nom 6": "Paz SEIS",
        "cordoba | cordoba | nom 5": "Sol CINCO",
        "cordoba | rio cuarto | nom 7": "Teo SIETE",
    }


def test_cruce_con_los_nombres_de_fila_del_dataset():
    guia = {"cordoba | cordoba | nom 5": {"magistrado": "X"},
            "cordoba | rio cuarto | nom 3": {"magistrado": "Y"}}
    ver = lambda f: (s.buscar_juez_provincial(f, guia) or {}).get("magistrado")
    assert ver("Córdoba | Cordoba | Juzgado Juzg 1A Inst Civ Com  5A Nom-Sec") == "X"
    assert ver("Córdoba | Rio Cuarto | Juzgado J.1A Inst.C.C.Fam.3A-Sec.5 - Rio Cuarto") == "Y"
    assert ver("Córdoba | Rio Cuarto | Juzgado J.1A Inst.C.C.Fam.7A") is None
