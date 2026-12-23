"""
Titulares de los juzgados civiles y comerciales de Córdoba y Río Cuarto, según
la nómina de magistrados en PDF del Poder Judicial. Agrega a
jueces_provinciales.json.

Se corre a mano (necesita pdfplumber): python scraper_jueces_cordoba.py [nomina.pdf]
"""
import io
import re
import sys
from urllib.request import Request, urlopen

from scraper_jueces_pba import guardar

URL = ("https://www.justiciacordoba.gob.ar/Estatico/justiciaCordoba/files/Contenido/"
       "OficinasJudiciales/magistradosFuncionarios/"
       "N%C3%B3mina%20de%20magistrados%20y%20funcionarios%20judiciales.pdf")
CAPITAL = re.compile(r"JUZG 1A INST CIV COM ?(\d+)A NOM(?:\s*\(cid:\d+\))?$")
RIO_CUARTO = re.compile(r"JUZG\.1A\.? ?INST\.(?:CIV\.COM\.FLIA\.(\d+)A\.NOM|(\d+)A NOM\.CIV\.COM\.FLIA\."
                        r"|C/COMP\.CIV\.COM\.FLIA\.Y CONC\.(\d+)A\.NOM\.)(?:-SEC\.\d+\.)?-RIO CUARTO")
PERSONA = re.compile(r"^([^,]+), (.+?) (JUEZ|SECRETARIO|PROSECRETARIO|RELATOR)(/A .*)$")
PIE = re.compile(r"Of\. de Personal|^Nómina de Magistrados|^Datos al|^\d+$")


def extraer(lineas):
    """clave "cordoba | ciudad | nom N" → titular. Cualquier línea que no sea una
    persona ni un pie de página es otro organismo y corta el juzgado actual."""
    resultado, clave = {}, None
    for linea in lineas:
        linea = linea.strip()
        if not linea or PIE.search(linea):
            continue
        persona = PERSONA.match(linea)
        if persona:
            apellido, nombre, cargo, resto = persona.groups()
            if clave and cargo == "JUEZ" and resto == "/A DE 1RA. INSTANCIA":
                resultado[clave] = {"magistrado": f"{nombre} {apellido}", "en_licencia": False}
            continue
        capital, rio = CAPITAL.match(linea), RIO_CUARTO.match(linea)
        if capital:
            clave = f"cordoba | cordoba | nom {capital.group(1)}"
        elif rio:
            clave = f"cordoba | rio cuarto | nom {next(g for g in rio.groups() if g)}"
        else:
            clave = None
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
    al = next((m.group(1) for m in (re.search(r"Datos al (\d\d/\d\d/\d{4})", x) for x in lineas) if m), None)
    if not al:
        sys.exit("La nómina no dice a qué fecha están los datos: no se escribe nada.")
    guardar("cordoba", f"Nómina de magistrados del Poder Judicial de Córdoba (datos al {al})",
            URL, extraer(lineas), minimo=30)


if __name__ == "__main__":
    main()
