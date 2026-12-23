"""
Titulares de los juzgados civiles y comerciales de la provincia de Buenos Aires,
según la Guía Judicial de la SCBA. Escribe jueces_provinciales.json, que después
usa scraper_juzgados_nacional.py.

Se corre a mano: python scraper_jueces_pba.py
"""
import html as html_lib
import json
import re
import sys
import unicodedata
from datetime import date
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

ROOT = Path(__file__).parent
URL = "https://scba.gov.ar/guia/organismos.asp"

# La guía nombra algunos asientos distinto que el dataset de oralidad.
CIUDADES = {
    "general san martin": "san martin",
    "san nicolas de los arroyos": "san nicolas",
    "banfield": "lomas de zamora",
    "moreno": "moreno-general rodriguez",
    "general rodriguez": "moreno-general rodriguez",
}


def normalizar(texto):
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return " ".join(sin_tildes.lower().split())


def extraer(html):
    """clave "buenos aires | ciudad | juzgado N" → titular. Sin juez, no hay entrada."""
    resultado = {}
    partes = re.split(r"<tr><td>(?=Juzgado en lo Civil y Comercial)", html)
    for parte in partes[1:]:
        parte = parte.split("<tr><td>")[0]  # hasta el próximo organismo
        celdas = [html_lib.unescape(c).strip() for c in re.findall(r"(.*?)</td>(?:<td>)?", parte)]
        numero = re.search(r"N\s*[º°]\s*(\d+)", celdas[0])
        juez = re.search(r"<b>Jueza?(?: [^<:]*)?:</b>\s*(?:Dra?\.)?\s*([^<]+)", parte)
        if not numero or not juez or len(celdas) < 5:
            continue
        ciudad = normalizar(celdas[4])
        nombre, _, nota = " ".join(html_lib.unescape(juez.group(1)).split()).partition(" - ")
        clave = f"buenos aires | {CIUDADES.get(ciudad, ciudad)} | juzgado {numero.group(1)}"
        resultado[clave] = {"magistrado": nombre, "en_licencia": "licencia" in nota.lower()}
    return resultado


def main():
    datos = urlencode({"reparticion": "Juzgado", "fuero": "Civil y Comercial",
                       "tope": "500", "buscar": "Buscar"}).encode()
    with urlopen(URL, data=datos, timeout=90) as r:
        jueces = extraer(r.read().decode("cp1252", "replace"))
    if len(jueces) < 100:
        sys.exit(f"Solo {len(jueces)} juzgados con titular: la guía cambió, no se escribe nada.")
    salida = {"fuente": "Guía Judicial de la Suprema Corte de Buenos Aires",
              "url": URL, "consultado": date.today().isoformat(),
              "juzgados": dict(sorted(jueces.items()))}
    (ROOT / "jueces_provinciales.json").write_text(
        json.dumps(salida, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(jueces)} titulares")


if __name__ == "__main__":
    main()
