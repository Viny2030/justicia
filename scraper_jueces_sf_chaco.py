"""
Titulares de los juzgados civiles de Santa Fe (ciudad) y Rosario y del Chaco,
según las guías judiciales oficiales. Agrega a jueces_provinciales.json.

Se corre a mano: python scraper_jueces_sf_chaco.py
"""
import html as html_lib
import re
from urllib.parse import urlencode

from scraper_jueces_pba import bajar, guardar, normalizar

SF_URL = "https://www.justiciasantafe.gov.ar/reportes/reports/guia_judicial/?slug=circunscripcion-no"
CH_URL = "https://www.justiciachaco.gov.ar/index.php?action=stj_dependencias"
CH_DATOS = "https://www.justiciachaco.gov.ar/views/modules/stj/db_dependencias{}2.php"
ORDINALES = {"primera": 1, "segunda": 2, "tercera": 3, "cuarta": 4, "quinta": 5, "sexta": 6,
             "septima": 7, "octava": 8, "novena": 9, "decima": 10}
CIUDADES_CHACO = {"presidencia roque saenz pena": "pcia. roque saenz pena",
                  "general san martin": "gral. san martin",
                  "general jose de san martin": "gral. san martin"}


def _lineas(html):
    html = re.sub(r"(?s)<!--.*?-->|<(script|style).*?</\1>", "", html)
    texto = html_lib.unescape(re.sub(r"<[^>]+>", "\n", html))
    return [" ".join(x.split()) for x in texto.split("\n") if x.strip()]


def extraer_santafe(html, ciudad):
    """Solo la primera sección civil y comercial (la ciudad cabecera) y la de
    responsabilidad extracontractual."""
    lineas = _lineas(html)
    resultado, tipo, numero, vistos = {}, None, None, set()
    for i, linea in enumerate(lineas):
        plano = normalizar(linea)
        if plano.startswith("juzgados ") and not re.search(r"\d\.?$", plano):
            tipo = ("distrito" if plano.endswith("distrito en lo civil y comercial")
                    else "extracontractual" if "extracontractual" in plano else None)
            if tipo in vistos:
                tipo = None
            vistos.add(tipo)
            numero = None
            continue
        if not tipo:
            continue
        m = re.match(r"juzgados? .*?n(?:ro)?\s*[.°o]?\s*(\d+)", plano.replace("º", "o"))
        nom = re.match(r"(decimo )?(\w+) nominacion", plano)
        if m or (nom and nom.group(2) in ORDINALES):
            numero = int(m.group(1)) if m else ORDINALES[nom.group(2)] + (10 if nom.group(1) else 0)
        elif numero and plano in ("juez", "jueza") and i + 1 < len(lineas):
            juez = re.match(r":?\s*DRA?\.\s*(.+)", lineas[i + 1], re.I)
            if juez:
                clave = f"santa fe | {ciudad} | {tipo} | juzgado {numero}"
                resultado[clave] = {"magistrado": juez.group(1).strip(" ."), "en_licencia": False}
            numero = None
    return resultado


def fila_chaco(titulo, datos, cargos):
    """(clave, titular) de un juzgado, o None si no hay localidad o juez."""
    numero = re.search(r"N\s*[º°]\s*(\d+)", titulo)
    ciudad = re.search(r"Localidad: </b>\s*([^<]+)", datos)
    juez = re.search(r"<b>JUEZ: </b>.*?<i>([^<]+)</i>", cargos, re.S)
    if not (ciudad and juez):
        return None
    ciudad = normalizar(ciudad.group(1))
    ciudad = CIUDADES_CHACO.get(ciudad, ciudad)
    nombre = " ".join(html_lib.unescape(juez.group(1)).split(" - ", 1)[-1].split())
    # Sin número en el título es el único juzgado civil de su localidad: el 1.
    return (f"chaco | {ciudad} | juzgado {ciudad} - {numero.group(1) if numero else 1}",
            {"magistrado": nombre, "en_licencia": False})


def main():
    sf = {}
    for n, ciudad in ((1, "santa fe"), (2, "rosario")):
        sf.update(extraer_santafe(bajar(f"{SF_URL}{n}"), ciudad))
    guardar("santa fe", "Guía Judicial del Poder Judicial de Santa Fe", f"{SF_URL}2", sf, minimo=20)

    chaco = {}
    enlaces = re.findall(r'id="linkid_(\d+)">(JUZGADO CIVIL[^<]*?COMERCIAL[^<]*)<', bajar(CH_URL))
    repetidas = set()
    for iddep, titulo in enlaces:
        form = urlencode({"id_depen": iddep}).encode()
        fila = fila_chaco(titulo, bajar(CH_DATOS.format(""), form),
                          bajar(CH_DATOS.format("_estructuras"), form))
        if fila:
            if fila[0] in chaco:  # dos juzgados con la misma clave: no se sabe cuál es
                repetidas.add(fila[0])
            chaco[fila[0]] = fila[1]
    chaco = {k: v for k, v in chaco.items() if k not in repetidas}
    guardar("chaco", "Dependencias del Poder Judicial del Chaco", CH_URL, chaco, minimo=15)


if __name__ == "__main__":
    main()
