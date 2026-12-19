"""La página de juzgados no puede presentar como nacionales a juzgados
provinciales, ni como dato real un costo que supone $500 M para todos.

Lee el código fuente: la corrida de GitHub no instala fastapi."""
import os

APP = os.path.join(os.path.dirname(__file__), "..", "dashboard_operativo", "app.py")


def test_pagina_de_juzgados():
    with open(APP, encoding="utf-8") as f:
        pagina = f.read().split("def pagina_nacional():", 1)[1]
    assert "Juzgados Nacionales" not in pagina
    assert "Juzgados relevados en el país" in pagina
    assert "No es un dato presupuestario" in pagina
    assert pagina.lower().count("supone $500") >= 3
