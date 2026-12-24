"""Todo juzgado sin titular explica por qué, y el que tiene titular no lleva motivo."""
import json
import os

RAIZ = os.path.join(os.path.dirname(__file__), "..")


def test_archivo_publicado_explica_cada_juzgado_sin_titular():
    with open(os.path.join(RAIZ, "juzgados_nacional.json"), encoding="utf-8") as f:
        filas = json.load(f)
    genericos = "Sin titular en las fuentes cargadas."
    assert [r["juzgado"] for r in filas
            if bool(r["magistrado"]) == bool(r.get("motivo_sin_titular"))
            or r.get("motivo_sin_titular") == genericos] == []
