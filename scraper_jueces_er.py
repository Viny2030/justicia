"""
Titulares de los juzgados civiles de Entre Ríos, según las páginas de cada
jurisdicción de la Guía Judicial. Agrega a jueces_provinciales.json.

Se corre a mano: python scraper_jueces_er.py
"""
import html as html_lib
import re

from scraper_jueces_pba import bajar, guardar, normalizar

URL = "https://www.jusentrerios.gov.ar/gestion-humana-carga/jurisdiccion-{}/"
# página de la guía → ciudad como la nombra el dataset de oralidad
JURISDICCIONES = {
    "chajari": "chajari", "colon": "colon", "concepcion-del-uruguay": "uruguay",
    "concordia": "concordia", "diamante": "diamante", "federacion": "federacion",
    "federal": "federal", "feliciano": "feliciano", "gualeguay": "gualeguay",
    "gualeguaychu": "gualeguaychu", "islas-del-ibicuy": "islas del ibicuy", "la-paz": "la paz",
    "nogoya": "nogoya", "parana-2": "parana", "rosario-del-tala": "tala",
    "san-salvador": "san salvador", "victoria": "victoria", "villaguay": "villaguay",
}


def _lineas(html):
    html = re.sub(r"(?s)<!--.*?-->|<(script|style).*?</\1>", "", html)
    # las etiquetas de formato parten palabras ("J<span>UZGADO"): se quitan sin cortar
    html = re.sub(r"</?(span|strong|b|em|i|u|a|font)\b[^>]*>", "", html)
    texto = html_lib.unescape(re.sub(r"<[^>]+>", "\n", html))
    return [" ".join(x.split()) for x in texto.split("\n") if x.strip()]


def extraer(html, ciudad):
    resultado, civil, numero = {}, False, 1
    lineas = _lineas(html)
    for i, linea in enumerate(lineas):
        plano = normalizar(linea)
        num = re.match(r"juzgado n\D{0,2}(\d+)", plano.replace("º", "").replace("°", ""))
        cargo = re.match(r"jueza? civil y comercial n\D{0,2}(\d+)$", plano.replace("º", "").replace("°", ""))
        if cargo:
            # algunas jurisdicciones ponen el cargo como título y el nombre abajo
            juez = re.match(r"dra?\.\s*(.+)", "".join(lineas[i + 1:i + 2]), re.I)
            if juez:
                clave = f"entre rios | {normalizar(ciudad)} | juzgado {int(cargo.group(1))}"
                resultado.setdefault(clave, {"magistrado": juez.group(1).strip(" ."), "en_licencia": False})
        elif num:
            numero = int(num.group(1))
        elif plano.startswith(("juzgado", "camara", "tribunal")):
            civil = plano.startswith("juzgado") and "civil" in plano and "paz" not in plano
            numero = 1
        elif civil and numero:
            juez = re.match(r"jueza?\s*:\s*(?:dra?\.\s*)?(.*)", linea, re.I)
            if juez:
                nombre = juez.group(1).strip(" .")
                if nombre:
                    clave = f"entre rios | {normalizar(ciudad)} | juzgado {numero}"
                    resultado.setdefault(clave, {"magistrado": nombre, "en_licencia": False})
                numero = None
    return resultado


def main():
    jueces = {}
    for pagina, ciudad in JURISDICCIONES.items():
        jueces.update(extraer(bajar(URL.format(pagina)), ciudad))
    guardar("entre rios", "Guía Judicial del Poder Judicial de Entre Ríos",
            "https://www.jusentrerios.gov.ar/guia-judicial/", jueces, minimo=20)


if __name__ == "__main__":
    main()
