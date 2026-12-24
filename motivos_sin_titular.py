"""
Por qué un juzgado figura sin titular. Cada texto dice lo que se vio en la guía
oficial (consultada el 24/12/2026); las claves son las de normalizar(juzgado).
El motivo solo se publica mientras el juzgado siga sin titular.
"""
NO_NOMBRA = "La guía oficial lista el juzgado sin nombrar juez."
SIN_CIRCUITO = ("La guía oficial vigente no lista juzgados de circuito en la ciudad de {}; "
                "las estadísticas son anteriores.")

POR_JUZGADO = {
    "buenos aires | lanus | juzgado 2": "La guía de la SCBA ubica el Juzgado N° 2 del departamento "
        "Avellaneda-Lanús en Avellaneda; no confirmamos que sea este.",
    "chaco | resistencia | juzgado resistencia - 4": NO_NOMBRA,
    "entre rios | federal | juzgado 1": "La guía oficial deja vacío el nombre del juez.",
    "entre rios | feliciano | juzgado 1": "La guía oficial no registra un juzgado civil y comercial: "
        "la materia civil figura a cargo del juez de garantías.",
    "entre rios | parana | juzgado 8": "La guía oficial indica que el Juzgado N° 8 ya no existe: "
        "su competencia residual pasó al N° 5.",
    "santa fe | santa fe | distrito | juzgado 1": "La guía oficial informa «Juez a cargo», sin nombrar titular.",
    "tucuman | capital | juzgado civil y com 4": NO_NOMBRA,
    "tucuman | capital | juzgado civil y com 8": NO_NOMBRA,
    "juzgados federales": "La fila del PJN no identifica un juzgado en particular.",
}

# Grupos enteros: el primer comienzo de clave que coincide.
POR_GRUPO = {
    "santiago del estero | ": "Todavía no cargamos la guía judicial de Santiago del Estero.",
    "chubut | ": "En Chubut hay juzgados civiles y de ejecución con la misma numeración y las "
        "estadísticas no dicen a cuál se refieren.",
    "santa fe | rosario | circuito | ": SIN_CIRCUITO.format("Rosario"),
    "santa fe | santa fe | circuito | ": SIN_CIRCUITO.format("Santa Fe"),
    "tucuman | concepcion | ": "El buscador de la guía oficial no lista este juzgado en Concepción.",
    "san juan | ": "No pudimos identificar al juez en la Guía Judicial 2026.",
}

GENERICO = "Sin titular en las fuentes cargadas."


def motivo(clave):
    return (POR_JUZGADO.get(clave)
            or next((t for inicio, t in POR_GRUPO.items() if clave.startswith(inicio)), GENERICO))
