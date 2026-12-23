"""
Titulares de los juzgados civiles de Tucumán (Capital y Concepción) y de Tierra
del Fuego, según sus guías judiciales. Agrega a jueces_provinciales.json.

Se corre a mano: python scraper_jueces_tuc_tdf.py
"""
import html as html_lib
import re

from scraper_jueces_pba import bajar, guardar, normalizar

TUC_URL = "https://www.justucuman.gov.ar/guia-judicial/buscador/centro-judicial-capital"
TDF_URL = "https://justierradelfuego.gov.ar/{}/"
TDF_PAGINAS = (("d", "sur", "djs"), ("guia-judicial-web-distrito-judicial-norte", "norte", "djn"))
CENTROS = {"1": "capital", "4": "concepcion"}
ROMANOS = {"I": 1, "V": 5, "X": 10}


def _lineas(html):
    html = re.sub(r"(?s)<!--.*?-->|<(script|style).*?</\1>", "", html)
    html = re.sub(r"</?(span|strong|b|em|u|a|font)\b[^>]*>", "", html)
    texto = html_lib.unescape(re.sub(r"<[^>]+>", "\n", html))
    return [" ".join(x.split()) for x in texto.split("\n") if x.strip()]


def _romano(texto):
    valores = [ROMANOS[c] for c in texto]
    return sum(-v if v < max(valores[i:]) else v for i, v in enumerate(valores))


def extraer_tucuman(html, centro):
    """Cada persona viene como nombre, cargo y oficina en líneas seguidas."""
    lineas, resultado = _lineas(html), {}
    for nombre, cargo, oficina in zip(lineas, lineas[1:], lineas[2:]):
        persona = re.match(r"Dra?\. ([^,]+), (.+)$", nombre)
        juzgado = re.match(r"Juzgado.*(Civil y Comercial Común|Documentos y Locaciones) ([IVX]+)\b", oficina)
        if persona and juzgado and re.match(r"Juez(a)?( de [Ii]a\. Instancia)?$", cargo, re.I):
            tipo = "civil y com" if "Comercial" in juzgado.group(1) else "doc y loc"
            clave = f"tucuman | {centro} | juzgado {tipo} {_romano(juzgado.group(2))}"
            resultado[clave] = {"magistrado": f"{persona.group(2)} {persona.group(1)}",
                                "en_licencia": False}
    return resultado


def extraer_tdf(html, distrito, sigla):
    lineas, resultado, numero = _lineas(html), {}, None
    for i, linea in enumerate(lineas):
        if linea.startswith(("Juzgado", "Cámara", "Sala")):
            civil = re.match(r"Juzgado.*en lo Civil y Comercial\D{0,4}(\d+)$", linea)
            numero = civil.group(1) if civil else None
        elif numero and re.match(r"Juez(a)?\s*(:|$)", linea):
            # el nombre viene en la misma línea o en la siguiente
            resto = linea.partition(":")[2].strip() or "".join(lineas[i + 1:i + 2])
            juez = re.match(r"Dra?\. (.+)", resto)
            if juez:
                resultado[f"tierra del fuego | {distrito} | juzgado {sigla}{numero}"] = {
                    "magistrado": juez.group(1), "en_licencia": False}
            numero = None
    return resultado


def main():
    opciones = re.findall(r'<option value="(\d+)"\s+data-fuero="\d+" data-centro="(\d+)" '
                          r'data-tipo="9"\s*([^>]*)>\s*([^<]+)', bajar(TUC_URL))
    tucuman = {}
    for oficina, centro, estado, nombre in opciones:
        nombre = normalizar(html_lib.unescape(nombre))
        if centro in CENTROS and "none" not in estado and "civil" in nombre:
            pagina = bajar(f"{TUC_URL}?apellido=&nombre=&centro={centro}&fuero=&tipo_oficina=9&oficina={oficina}")
            tucuman.update(extraer_tucuman(pagina, CENTROS[centro]))
    guardar("tucuman", "Guía Judicial del Poder Judicial de Tucumán", TUC_URL, tucuman, minimo=15)

    tdf = {}
    for pagina, distrito, sigla in TDF_PAGINAS:
        tdf.update(extraer_tdf(bajar(TDF_URL.format(pagina)), distrito, sigla))
    guardar("tierra del fuego", "Guía Judicial del Poder Judicial de Tierra del Fuego",
            TDF_URL.format("guia-judicial"), tdf, minimo=3)


if __name__ == "__main__":
    main()
