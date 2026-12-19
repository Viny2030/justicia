"""La página de juzgados no puede presentar como nacionales a juzgados
provinciales, ni como dato real un costo que supone $500 M para todos."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from dashboard_operativo.app import pagina_nacional  # noqa: E402


def test_pagina_de_juzgados():
    r = pagina_nacional()
    html = r if isinstance(r, str) else r.body.decode("utf-8")
    assert "Juzgados Nacionales" not in html
    assert "Juzgados relevados en el país" in html
    assert "No es un dato presupuestario" in html
    assert html.count("supone $500") + html.count("Supone $500") >= 3
