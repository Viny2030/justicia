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
from urllib.request import Request, urlopen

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


def bajar(url, datos=None):
    pedido = Request(url, data=datos, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(pedido, timeout=90) as r:
        crudo = r.read()
    try:
        return crudo.decode("utf-8")
    except UnicodeDecodeError:
        return crudo.decode("cp1252", "replace")


def guardar(provincia, fuente, url, jueces, minimo):
    """Reemplaza los titulares de una provincia sin tocar los de las demás."""
    if len(jueces) < minimo:
        sys.exit(f"{provincia}: solo {len(jueces)} titulares: la guía cambió, no se escribe nada.")
    ruta = ROOT / "jueces_provinciales.json"
    actual = json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}
    fuentes = actual.get("fuentes", {})
    juzgados = {k: v for k, v in actual.get("juzgados", {}).items()
                if not k.startswith(f"{provincia} | ")}
    fuentes[provincia] = {"fuente": fuente, "url": url, "consultado": date.today().isoformat()}
    juzgados.update(jueces)
    ruta.write_text(json.dumps({"fuentes": fuentes, "juzgados": dict(sorted(juzgados.items()))},
                               ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{provincia}: {len(jueces)} titulares")


def main():
    datos = urlencode({"reparticion": "Juzgado", "fuero": "Civil y Comercial",
                       "tope": "500", "buscar": "Buscar"}).encode()
    guardar("buenos aires", "Guía Judicial de la Suprema Corte de Buenos Aires", URL,
            extraer(bajar(URL, datos)), minimo=100)


if __name__ == "__main__":
    main()
