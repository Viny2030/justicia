"""La página de juzgados no puede presentar como nacionales a juzgados
provinciales, ni volver a mostrar un costo que suponía $500 M para todos.

Lee el código fuente: la corrida de GitHub no instala fastapi."""
import json
import os

RAIZ = os.path.join(os.path.dirname(__file__), "..")


def _leer(*ruta):
    with open(os.path.join(RAIZ, *ruta), encoding="utf-8") as f:
        return f.read()


def test_pagina_de_juzgados():
    pagina = _leer("dashboard_operativo", "app.py").split("def pagina_nacional():", 1)[1]
    assert "Juzgados Nacionales" not in pagina
    assert "Juzgados relevados en el país" in pagina


def test_sin_costo_supuesto():
    for archivo in (("dashboard_operativo", "app.py"), ("main.py",), ("scraper_juzgados_nacional.py",)):
        codigo = _leer(*archivo)
        assert "costo_por_causa" not in codigo and "500_000_000" not in codigo and "#costo" not in codigo
    assert not any(k.startswith("costo") for fila in json.loads(_leer("juzgados_nacional.json")) for k in fila)


def test_encabezados_y_celdas_de_la_tabla_coinciden():
    pagina = _leer("dashboard_operativo", "app.py").split("def pagina_nacional():", 1)[1]
    encabezado = pagina.split("<thead", 1)[1].split("</thead>", 1)[0].count("<th ")
    fila = pagina.split("nac-tr-click", 1)[1].split("</tr>", 1)[0].count("<td ")
    assert encabezado == fila == int(pagina.split('colspan="', 1)[1].split('"', 1)[0])
    cols = pagina.split("const cols = [", 1)[1].split("]", 1)[0].count("'") // 2
    nombres = pagina.split("const headers = [", 1)[1].split("]", 1)[0].count("'") // 2
    assert cols == nombres
