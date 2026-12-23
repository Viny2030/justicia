"""
Titulares de los juzgados civiles, laborales, comercial y contencioso de San
Juan, según la Guía Judicial en PDF. Agrega a jueces_provinciales.json.

Se corre a mano (necesita pdfplumber): python scraper_jueces_sj.py [guia.pdf]
"""
import io
import re
import sys
from urllib.request import Request, urlopen

from scraper_jueces_pba import guardar, normalizar

URL = "https://www.jussanjuan.gov.ar/wp-content/uploads/2026/05/GUIA-JUDICIAL-2026-2.pdf"
ORDINALES = {"primer": 1, "segundo": 2, "tercer": 3, "cuarto": 4, "quinto": 5, "sexto": 6,
             "septimo": 7, "octavo": 8, "noveno": 9, "decimo": 10, "decimo primer": 11}
ESPECIALES = {"juzgado comercial especial": "juzgado especial - comercial especial",
              "contencioso administrativo": "juzgado administrativo - contencioso"}


def _juzgado(linea):
    plano = normalizar(linea)
    if plano in ESPECIALES:
        return ESPECIALES[plano]
    m = re.match(r"(.+?) juzgado (civil|laboral)\b", plano)
    if m and m.group(1) in ORDINALES:
        return f"juzgado {m.group(2)} - {ORDINALES[m.group(1)]}"
    return None


def extraer(lineas):
    """El juez es el nombre que sigue a la línea "JUEZ"/"JUEZA" del bloque."""
    resultado, actual, desde = {}, None, 0
    for i, linea in enumerate(lineas):
        juzgado = _juzgado(linea)
        if juzgado:
            actual, desde = juzgado, i
        elif actual and i - desde > 3:
            actual = None  # el cargo aparece enseguida; más abajo ya es otro organismo
        elif actual and linea.strip() in ("JUEZ", "JUEZA") and i + 1 < len(lineas):
            juez = re.match(r"DRA?\. ([^,]+), (.+)", lineas[i + 1].strip())
            if juez:
                resultado[f"san juan | {actual}"] = {
                    "magistrado": f"{juez.group(2)} {juez.group(1).strip()}", "en_licencia": False}
            actual = None
    return resultado


def main():
    import pdfplumber

    if len(sys.argv) > 1:
        origen = sys.argv[1]
    else:
        with urlopen(Request(URL, headers={"User-Agent": "Mozilla/5.0"}), timeout=120) as r:
            origen = io.BytesIO(r.read())
    with pdfplumber.open(origen) as pdf:
        lineas = [l["text"] for p in pdf.pages for l in p.extract_text_lines()]
    guardar("san juan", "Guía Judicial 2026 del Poder Judicial de San Juan", URL,
            extraer(lineas), minimo=10)


if __name__ == "__main__":
    main()
