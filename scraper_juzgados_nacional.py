#!/usr/bin/env python3
"""
scraper_juzgados_nacional.py
============================
Obtiene estadísticas de TODOS los juzgados del PJN (Poder Judicial de la Nación).
Fuentes:
  1. estadisticas.pjn.gov.ar — CSVs de sentencias/movimiento/trámite por jurisdicción
  2. datos_jus/oralidad         — causas civiles individuales (Clearance Rate, Disposition Time)
  3. magistrados.json           — nombre del juez titular + antigüedad (solo federal y nacional)
  4. vacantes.json              — vacancia / concurso activo

Salida:  juzgados_nacional.json   — 1 fila por juzgado con todas las métricas
         juzgados_nacional.csv    — idem en CSV

Uso:
  python scraper_juzgados_nacional.py
  python scraper_juzgados_nacional.py --resume      # retomar descarga interrumpida
  python scraper_juzgados_nacional.py --max-pages 200
  python scraper_juzgados_nacional.py --skip-crawl  # usar solo CSVs ya descargados
"""

import os, re, json, time, zipfile, logging, argparse, codecs, unicodedata
from io import BytesIO, StringIO
from pathlib import Path
from datetime import datetime, date, timedelta
from collections import defaultdict, Counter
from urllib.parse import urljoin, urlparse

import pandas as pd

from motivos_sin_titular import motivo as motivo_sin_titular

from scraper_jueces_pba import normalizar

# ── CONFIG ────────────────────────────────────────────────────────────────────
ROOT       = Path(__file__).parent
OUT_JSON   = ROOT / "juzgados_nacional.json"
OUT_CSV    = ROOT / "juzgados_nacional.csv"
CSV_DIR    = ROOT / "pjn_estadisticas"
DATOS_JUS  = ROOT / "datos_jus"
DELAY      = 1.2
TIMEOUT    = 45
HOY        = date.today()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

# ── HELPERS ───────────────────────────────────────────────────────────────────

def safe_num(v):
    try:
        s = re.sub(r"[^\d\.\-]", "", str(v).strip().replace(",", "."))
        return int(float(s)) if s and s != "-" else 0
    except:
        return 0

def _nfc(s):
    """Normaliza a NFC para eliminar diferencias invisibles de encoding (ej: acentos compuestos vs descompuestos)."""
    if not s:
        return ""
    return unicodedata.normalize("NFC", str(s).strip())

def decode_bytes(raw):
    for enc in ("cp1252", "latin-1", "utf-8-sig", "utf-8"):
        try:
            return raw.decode(enc)
        except:
            pass
    return raw.decode("latin-1", errors="replace")

# FIX #2: helper para corregir mojibake (latin-1 interpretado como utf-8) en magistrados.json
def _fix_enc(s):
    """Corrige doble-encoding común: 'CÃ¡mara' → 'Cámara'"""
    if not isinstance(s, str):
        return s
    try:
        return s.encode('latin-1').decode('utf-8')
    except:
        return s

def _inferir_fuero(organismo: str, jurisdiccion: str, objeto: str) -> str:
    """
    Infiere el fuero/materia desde nombre del organismo, jurisdicción u objeto principal.
    Prioridad: nombre del organismo > jurisdicción > presencia de datos de oralidad civil.
    """
    org = (organismo or "").lower()
    jur = (jurisdiccion or "").lower()
    if "federal" in jur:                              return "Federal"
    if "comercial" in org:                            return "Comercial"
    if "laboral" in org:                              return "Laboral"
    if "penal" in org or "criminal" in org:           return "Penal"
    if "familia" in org or "menores" in org:          return "Familia"
    if "seguridad social" in org:                     return "Seg. Social"
    if "civil" in org:                                return "Civil"
    if objeto:                                        return "Civil"  # datos_jus = siempre civil
    if "federal" in org:                              return "Federal"
    return ""

# ── PASO 1+2: CRAWL + DESCARGA real de estadisticas.pjn.gov.ar ───────────────
# NOTA (2026-07-08): la implementación vieja (requests+BeautifulSoup sobre
# <a href>) no encontraba nada — las rutas SEEDS (civil.php, comercial.php...)
# dan 404 desde que el sitio se reescribió con ruteo CodeIgniter, y el buscador
# en cascada Año/Jurisdicción del HTML actual llama a endpoints JSON que
# ignoran los parámetros que reciben (bug del backend, no de JS: un navegador
# real recibiría la misma respuesta rota). El crawl real ahora vive en
# pjn_id_crawler.py, que enumera el catálogo por ID directo
# (index.php/getUrlDescarga?id=N) — ver ese archivo para el detalle completo
# de la investigación. Acá sólo se importa y se invoca.

def crawl_y_descargar_pjn(max_id=None, resume=True):
    """Wrapper fino sobre pjn_id_crawler.crawl_y_descargar(). Además dispara
    los extractores best-effort de .xls 'libro' y PDF sobre lo nuevo que haya
    bajado (no tocan lo que ya estaba extraído si --resume)."""
    from pjn_id_crawler import crawl_y_descargar, MAX_ID_DEFAULT
    resultado = crawl_y_descargar(max_id=max_id or MAX_ID_DEFAULT, resume=resume)

    if resultado["xls"]:
        try:
            from pjn_extraer_libro_xls import procesar_archivo as _proc_xls, OUT_DIR as _XLS_OUT
            _XLS_OUT.mkdir(exist_ok=True)
            log.info(f"  Extrayendo hojas de {len(resultado['xls'])} .xls 'libro'...")
            for p in resultado["xls"]:
                _proc_xls(Path(p), solo_nuevos=True)
        except Exception as e:
            log.warning(f"  extractor xls libro no disponible/falló: {e}")

    if resultado["pdf"]:
        try:
            from pjn_extraer_pdf_tablas import procesar_archivo as _proc_pdf, OUT_DIR as _PDF_OUT
            _PDF_OUT.mkdir(exist_ok=True)
            log.info(f"  Extrayendo tablas de {len(resultado['pdf'])} PDFs...")
            for p in resultado["pdf"]:
                _proc_pdf(Path(p), solo_nuevos=True)
        except Exception as e:
            log.warning(f"  extractor pdf no disponible/falló: {e}")

    return resultado

# ── PASO 3: PARSE del formato PJN legacy (cp1250) ────────────────────────────

def parse_pjn_legacy(path_or_bytes):
    """Parsea CSVs en formato PJN legacy (cp1250, metadata en filas 0-8)."""
    if isinstance(path_or_bytes, (str, Path)):
        with open(path_or_bytes, "rb") as f:
            raw = f.read()
    else:
        raw = path_or_bytes

    texto = decode_bytes(raw)
    lines = texto.replace("\r\n","\n").replace("\r","\n").split("\n")
    if not lines:
        return []

    tipo = "tramite"
    for l in lines[:9]:
        cells = [c.strip() for c in l.split(";")]
        if "Movimiento de Sentencias" in cells[0]:  tipo = "sentencias"; break
        if "Recursos interpuestos"    in cells[0]:  tipo = "recursos";   break
        if "Resumen del per"          in cells[0]:  tipo = "resumen";    break

    meta = {"anio":"","jurisdiccion":"","tipo_csv": tipo}
    for i, l in enumerate(lines[:10]):
        cells = [c.strip() for c in l.split(";")]
        v = cells[0]
        m = re.match(r"[Aa]ño\s+(\d{4})", v)
        if m: meta["anio"] = m.group(1)
        if "Jurisdicci" in v: meta["jurisdiccion"] = re.sub(r"Jurisdicci[oó]n\s*","",v).strip()

    hr = None
    for i, l in enumerate(lines):
        cells = [c.strip() for c in l.split(";")]
        if cells[0] in ("Secretaría","Secretaria","Tribunal","tribunal"):
            hr = i; break
    if hr is None:
        return []

    registros = []
    org_actual = ""
    for l in lines[hr+3:]:
        cells = [c.strip() for c in l.split(";")]
        if not any(c for c in cells): continue
        if "Datos actualizados" in cells[0]: break
        if cells[0] and cells[0] not in ["-",""]:
            org_actual = cells[0]

        sec = cells[1] if len(cells) > 1 else ""
        organismo = f"{org_actual} | {sec}".strip(" |") if sec else org_actual

        r = {**meta, "organismo": organismo,
             "es_total": "Total" in org_actual or "Subtotal" in org_actual}

        if tipo == "sentencias":
            r.update({
                "pendientes_inicio":  safe_num(cells[2] if len(cells)>2 else 0),
                "agregadas":          safe_num(cells[3] if len(cells)>3 else 0),
                "dictadas_def":       safe_num(cells[5] if len(cells)>5 else 0),
                "dictadas_inter":     safe_num(cells[6] if len(cells)>6 else 0),
                "pendientes_cierre":  safe_num(cells[8] if len(cells)>8 else 0),
            })
            tot_dict = r["dictadas_def"] + r["dictadas_inter"]
            denom    = r["pendientes_inicio"] + r["agregadas"]
            r["clearance_rate"] = round(tot_dict / denom * 100, 1) if denom else 0.0
        elif tipo == "tramite":
            r.update({
                "en_tramite_inicio":  safe_num(cells[1] if len(cells)>1 else 0),
                "ingresos":          safe_num(cells[2] if len(cells)>2 else 0),
                "resueltos":         safe_num(cells[5] if len(cells)>5 else 0),
                "en_tramite_cierre": safe_num(cells[12] if len(cells)>12 else 0),
                "permanencia_breve": safe_num(cells[15] if len(cells)>15 else 0),
            })
            sub_a = safe_num(cells[4] if len(cells)>4 else 0)
            r["clearance_rate"] = round(r["resueltos"]/sub_a*100,1) if sub_a else 0.0
            r["disposition_time"] = r["permanencia_breve"]
        elif tipo == "recursos":
            r.update({
                "recursos_apelacion": safe_num(cells[2] if len(cells)>2 else 0),
                "otros_recursos":     safe_num(cells[3] if len(cells)>3 else 0),
            })

        registros.append(r)

    return registros

# ── PASO 4: PROCESAR ORALIDAD (per-causa → per-juzgado) ──────────────────────

def procesar_oralidad():
    if not DATOS_JUS.exists():
        log.warning("  datos_jus/ no encontrado")
        return {}

    filas = []
    for fname in sorted(os.listdir(DATOS_JUS)):
        if "oralidad-en-los-procesos-civiles" in fname and fname.endswith(".json") \
                and "encuesta" not in fname:
            try:
                with open(DATOS_JUS / fname, encoding="utf-8") as f:
                    d = json.load(f)
                chunk = d if isinstance(d, list) else d.get("data", d.get("results", []))
                filas.extend(chunk)
            except Exception as e:
                log.warning(f"  oralidad {fname}: {e}")

    # El mismo dataset trae las encuestas de satisfacción (una fila por respuesta,
    # no por causa): sin este filtro se contaban como causas pendientes.
    filas = [r for r in filas if "encuesta_pregunta" not in r]

    if not filas:
        return {}

    log.info(f"  Oralidad: {len(filas):,} causas individuales")

    # Fecha de corte del dataset = la fecha más reciente que aparece en él.
    # Las causas sin fecha de finalización se miden hasta esa fecha, no hasta
    # HOY: el dataset de oralidad es histórico, y medir contra HOY hacía que
    # disposition_time y la mora crecieran solos un día por día en cada corrida.
    fechas = []
    for r in filas:
        for campo in ("proceso_finalización_fecha", "proceso_finalizacion_fecha",
                      "causa_fecha_ingreso", "causa_fecha_recepcion"):
            v = str(r.get(campo) or "")[:10]
            try:
                fechas.append(date.fromisoformat(v))
            except ValueError:
                pass
    fecha_corte = min(max(fechas), HOY) if fechas else HOY
    log.info(f"  Oralidad: fecha de corte del dataset = {fecha_corte}")
    agg = defaultdict(lambda: {
        "causas": 0, "dias_total": 0, "dias_cnt": 0,
        "resueltas": 0, "mora": 0, "fechadas": 0, "objetos": Counter()
    })

    for r in filas:
        prov  = _nfc(r.get("provincia_nombre", ""))   # FIX #1: NFC normaliza acentos compuestos/descompuestos
        jnum  = str(r.get("juzgado_numero", "")).strip()
        if not jnum or jnum in ("0", ""):
            continue
        # El número se repite entre ciudades (y en Santa Fe entre tipos de juzgado):
        # con solo provincia y número se sumaban juzgados distintos en una fila.
        ciudad = _nfc(r.get("localidad_nombre") or "").strip().title()
        tipo = (r.get("juzgado_tipo") or "").strip()
        key = " | ".join(p for p in (prov, ciudad, tipo, f"Juzgado {jnum}") if p)

        fecha_i_str = r.get("causa_fecha_ingreso") or r.get("causa_fecha_recepcion","")
        # Santa Fe publica la columna sin tilde.
        fecha_f_str = r.get("proceso_finalización_fecha") or r.get("proceso_finalizacion_fecha", "")
        obj         = r.get("causa_objeto_litigio_descripcion","")

        agg[key]["causas"] += 1
        if obj:
            agg[key]["objetos"][obj] += 1

        try:
            fi = date.fromisoformat(fecha_i_str[:10])
            agg[key]["fechadas"] += 1
            if fecha_f_str:
                ff = date.fromisoformat(fecha_f_str[:10])
                dias = (ff - fi).days
                agg[key]["resueltas"] += 1
            else:
                ff = fecha_corte
                dias = (ff - fi).days
                if dias > 730:
                    agg[key]["mora"] += 1
            if dias > 0:
                agg[key]["dias_total"] += dias
                agg[key]["dias_cnt"]   += 1
        except:
            pass

    result = {}
    for key, v in agg.items():
        total = v["causas"]
        disp_time = round(v["dias_total"] / v["dias_cnt"], 0) if v["dias_cnt"] else 0
        cr = round(v["resueltas"] / total * 100, 1) if total else 0
        top_obj = v["objetos"].most_common(1)[0][0] if v["objetos"] else ""
        result[key] = {
            "total_causas":    total,
            "resueltas":       v["resueltas"],
            # Sin ninguna fecha de ingreso no hay forma de saber si hay mora.
            "mora_2anios":     v["mora"] if v["fechadas"] else None,
            "pct_mora":        round(v["mora"] / total * 100, 1) if v["fechadas"] else None,
            "disposition_time": disp_time,
            "clearance_rate":  cr,
            "objeto_principal": top_obj,
            "fuente_oralidad": True,
        }

    log.info(f"  Oralidad: {len(result)} juzgados procesados")
    return result

# ── PASO 5: CRUZAR con magistrados.json / vacantes.json ──────────────────────

# magistrados.json y vacantes.json son SOLO de la justicia federal y nacional.
# Las causas de oralidad son de juzgados provinciales ("Buenos Aires | Juzgado 1"),
# cuyos jueces no están en ese padrón. Antes se los buscaba por provincia y número,
# y después por número solo: se publicaban jueces federales como titulares de
# juzgados provinciales ajenos, con su índice de riesgo al lado (2026-12).
# Por eso solo vale el nombre completo del órgano, y si no está, queda sin dato.

SIN_JUEZ = {"magistrado": "", "fecha_jura": "", "antiguedad_anos": None,
            "en_licencia": None, "vacante": None}


def cargar_magistrados():
    """organo_nombre.lower() → titular. Los nombres que comparten varios cargos
    ("Sala I" existe en muchas cámaras) se descartan: no dicen de quién se habla."""
    path = ROOT / "magistrados.json"
    if not path.exists():
        log.warning("  magistrados.json no encontrado")
        return {}
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    data = d if isinstance(d, list) else list(d.values())[0]
    result, veces = {}, Counter()

    for r in data:
        org    = _nfc(_fix_enc(r.get("organo_nombre",""))).strip().lower()
        nombre = _nfc(_fix_enc(r.get("nombre_completo",""))).strip()
        if not org:
            continue
        jura  = r.get("fecha_jura","")
        antig = None
        try:
            antig = (HOY - date.fromisoformat(jura[:10])).days // 365
        except:
            pass
        veces[org] += 1
        result[org] = {
            "magistrado":      nombre,
            "fecha_jura":      jura,
            "antiguedad_anos": antig,
            "en_licencia":     r.get("en_licencia", False),
            "vacante":         r.get("vacante", False),
        }

    result = {org: e for org, e in result.items() if veces[org] == 1}
    log.info(f"  Magistrados cargados: {len(result)} órganos de un solo cargo "
             f"({len(veces) - len(result)} descartados por nombre repetido)")
    return result


# El PJN nombra estas filas distinto que el padrón. Son equivalencias revisadas
# una por una (mismo juzgado, misma ciudad y número), no una búsqueda aproximada.
ORGANOS_PJN = {
    f"juzgados federales | {fila}": f"juzgado federal de primera instancia {organo}"
    for fila, organo in {
        "caleta olivia":      "de caleta olivia",
        "comodoro rivadavia": "de comodoro rivadavia",
        "esquel":             "de esquel",
        "rawson n° 1":        "n° 1 de rawson",
        "rawson n° 2":        "n° 2 de rawson",
        "río gallegos":       "de rio gallegos",
        "río grande":         "de río grande",
        "ushuaia":            "de ushuaia",
    }.items()
}


def buscar_magistrado(organismo, mags):
    """Titular del órgano solo si el nombre completo coincide (o tiene equivalencia
    en ORGANOS_PJN); si no, SIN_JUEZ."""
    clave = _nfc(organismo).strip().lower()
    return mags.get(ORGANOS_PJN.get(clave, clave), SIN_JUEZ)

def cargar_jueces_provinciales():
    """Guías judiciales provinciales (scripts scraper_jueces_*.py)."""
    path = ROOT / "jueces_provinciales.json"
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    fuentes = {p: f"{f['fuente']}, consultada el {date.fromisoformat(f['consultado']):%d/%m/%Y}"
               for p, f in d["fuentes"].items()}
    return {k: {**v, "magistrado_fuente": fuentes[k.split(" | ")[0]]}
            for k, v in d["juzgados"].items()}


def buscar_juez_provincial(organismo, guia):
    """Solo coincidencia exacta de provincia, ciudad y número (sin mirar tildes).
    En Córdoba el número es el de la nominación, escrito dentro del nombre."""
    clave = normalizar(organismo)
    cba = re.match(r"(cordoba \| [^|]+ \| )juzgado .*?(\d+)a(?: nom|-sec|$)", clave)
    return guia.get(f"{cba.group(1)}nom {cba.group(2)}" if cba else clave)


def cargar_vacantes():
    path = ROOT / "vacantes.json"
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    data = d if isinstance(d, list) else list(d.values())[0]
    result = {}
    for r in data:
        org = _fix_enc(r.get("organo_nombre","")).strip()
        if org:
            result[org.lower()] = {
                "vacante":           True,
                "concurso_activo":   r.get("concurso_en_tramite", False),
                "concurso_numero":   r.get("concurso_numero",""),
                "ultimo_titular":    r.get("ultimo_titular",""),
            }
    return result

# ── PASO 6: CALCULAR SCORE DE RIESGO ─────────────────────────────────────────

WJP_CIVIL_BENCH    = 0.42
CEPEJ_CR_BENCH     = 100.0
CEPEJ_DT_BENCH     = 230
MORA_ALERTA        = 15.0

# Con menos causas que esto, un porcentaje de mora o de resolución no dice nada
# sobre el juzgado. Es un corte propio del sitio, no un criterio de la fuente.
MIN_CAUSAS_IRA = 10


def es_muestra_insuficiente(causas_oral, pjn_data):
    return not pjn_data and 0 < causas_oral < MIN_CAUSAS_IRA


def calcular_ira(r):
    if r.get("muestra_insuficiente"):
        return 0.0, "⚪"
    # FIX #2: si no hay datos estadísticos, no calcular IRA — retornar "sin_datos" string (no emoji)
    if r.get("sin_datos_estadisticos"):
        return 0.0, "sin_datos"

    score = 0
    pct_mora = r.get("pct_mora", 0) or 0
    score += min(30, pct_mora * 1.2)

    cr = r.get("clearance_rate", 100) or 100
    if cr < 100:
        score += min(25, (100 - cr) * 0.5)

    dt = r.get("disposition_time", 0) or 0
    if dt > CEPEJ_DT_BENCH:
        score += min(20, (dt - CEPEJ_DT_BENCH) / CEPEJ_DT_BENCH * 10)

    pend = r.get("pendientes_cierre", 0) or 0
    inic = r.get("pendientes_inicio", 1) or 1
    acum = pend / inic if inic > 0 else 1
    if acum > 1.0:
        score += min(15, (acum - 1.0) * 30)

    if r.get("vacante") and not r.get("concurso_activo"):
        score += 10

    ira = round(min(100, score), 1)
    semaforo = "🔴" if ira >= 60 else "🟡" if ira >= 30 else "🟢"
    return ira, semaforo

# ── PASO 7: PIPELINE COMPLETO ────────────────────────────────────────────────

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--resume",    action="store_true", help="retomar checkpoint (pjn_id_checkpoint.json)")
    ap.add_argument("--max-pages", "--max-id", dest="max_id", type=int, default=None,
                    help="ID máximo a sondear contra getUrlDescarga (ver pjn_id_crawler.py). "
                         "Default: MAX_ID_DEFAULT del módulo (~9500). El nombre --max-pages se "
                         "mantiene por compatibilidad con el workflow existente, pero ya no cuenta "
                         "páginas HTML — cuenta IDs de archivo.")
    ap.add_argument("--skip-crawl", action="store_true",
                    help="usar solo CSVs ya descargados en pjn_estadisticas/")
    args = ap.parse_args()

    CSV_DIR.mkdir(exist_ok=True)

    # ── 1+2. Crawl + descarga real PJN (pjn_id_crawler.py) ──
    todos_pjn = []

    if not args.skip_crawl:
        log.info("\n=== PASO 1+2: Crawl + descarga estadisticas.pjn.gov.ar ===")
        resultado = crawl_y_descargar_pjn(max_id=args.max_id, resume=args.resume)
        log.info(f"  CSV reales: {len(resultado['csv'])} | xls libro: {len(resultado['xls'])} "
                 f"| pdf: {len(resultado['pdf'])} | otros: {len(resultado['otros'])}")
    else:
        log.info("\n  --skip-crawl: usando CSVs ya descargados")

    # ── 2. Parsear CSVs descargados ──
    log.info("\n=== PASO 3: Parseo de CSVs PJN ===")
    juz_pjn = defaultdict(lambda: defaultdict(lambda: None))

    def _acumular(recs_list):
        for r in recs_list:
            if r.get("es_total"):
                continue
            org = str(r.get("organismo","")).strip()
            if not org or "total" in org.lower():
                continue
            # normalizar nombre de columnas
            r.setdefault("dictadas_def", r.get("dictadas_definitivas") or 0)
            r.setdefault("dictadas_inter", r.get("dictadas_interlocutorias") or 0)
            key = org.lower()
            if str(juz_pjn[key].get("anio","")) <= str(r.get("anio","")):
                juz_pjn[key].update({k: v for k, v in r.items() if v is not None})
                juz_pjn[key]["organismo"] = org

    # ── FIX #1: Cargar estadisticas_causas.json pre-parseado ──────────────────
    # Los CSVs en pjn_estadisticas/ fueron guardados por pandas (sin metadata PJN),
    # así que parse_csv no puede leerlos. estadisticas_causas.json fue generado
    # por scraper_estadisticas.py sobre los CSVs originales y tiene los datos correctos.
    ec_path = ROOT / "estadisticas_causas.json"
    if ec_path.exists():
        size_kb = ec_path.stat().st_size // 1024
        log.info(f"  Cargando estadisticas_causas.json pre-parseado ({size_kb}KB)")
        try:
            with open(ec_path, encoding="utf-8") as f:
                ec_data = json.load(f)
            _acumular(ec_data)
            log.info(f"  → {len(ec_data)} registros → {len(juz_pjn)} juzgados únicos en juz_pjn")
        except Exception as e:
            log.warning(f"  No se pudo cargar estadisticas_causas.json: {e}")
    else:
        log.warning("  estadisticas_causas.json no encontrado — ejecutá scraper_estadisticas.py primero")

    # ── Parsear CSVs descargados (complementario al JSON) ─────────────────────
    csv_files = list(CSV_DIR.glob("*.csv")) + list(CSV_DIR.glob("*.xlsx"))
    if csv_files:
        try:
            from scraper_estadisticas import parse_csv as _parse_csv_ext
            log.info(f"  Parseando {len(csv_files)} CSVs con scraper_estadisticas.parse_csv")
            ok_count = 0
            for fpath in csv_files:
                try:
                    recs = _parse_csv_ext(str(fpath))
                    if recs:
                        _acumular(recs)
                        ok_count += 1
                except Exception as e:
                    log.warning(f"  {fpath.name}: {e}")
            log.info(f"  CSVs con datos: {ok_count}/{len(csv_files)}")
        except ImportError:
            log.info(f"  Parseando {len(csv_files)} CSVs con parse_pjn_legacy")
            for fpath in csv_files:
                try:
                    recs = parse_pjn_legacy(fpath)
                    _acumular(recs)
                except Exception as e:
                    log.warning(f"  {fpath.name}: {e}")
    else:
        log.warning(f"  No se encontraron CSVs en {CSV_DIR}")

    log.info(f"  Juzgados parseados desde PJN CSVs+JSON: {len(juz_pjn)}")

    # ── 3. Oralidad ──
    log.info("\n=== PASO 4: Oralidad civil (per-causa) ===")
    oral = procesar_oralidad()

    # ── 4. Magistrados / Vacantes ──
    log.info("\n=== PASO 5: Cruce con magistrados y vacantes ===")
    mags = cargar_magistrados()
    vacs = cargar_vacantes()
    guia_provincial = cargar_jueces_provinciales()

    # ── 5. Unificar ──
    log.info("\n=== PASO 6: Unificación y cálculo IRA ===")
    juzgados_final = {}

    # FIX #1: índice oral con NFC + lowercase para match robusto
    oral_lc = {_nfc(k).lower(): v for k, v in oral.items()}

    todos_keys = set(juz_pjn.keys()) | set(oral_lc.keys())

    for key in todos_keys:
        pjn_data  = dict(juz_pjn.get(key, {}))
        # FIX #1: lookup NFC-normalizado elimina diferencias invisibles de encoding
        oral_data = oral_lc.get(_nfc(key).lower(), {})

        organismo = pjn_data.get("organismo") or key.title()

        oral_total     = oral_data.get("total_causas") or 0
        oral_resueltas = oral_data.get("resueltas") or 0
        oral_pendientes = max(oral_total - oral_resueltas, 0)

        pend_cierre  = pjn_data.get("pendientes_cierre") or oral_pendientes
        dict_def     = pjn_data.get("dictadas_def") or pjn_data.get("dictadas_definitivas") or oral_resueltas

        r = {
            "juzgado":           organismo,
            "jurisdiccion":      pjn_data.get("jurisdiccion",""),
            "fuero":             pjn_data.get("fuero","") or _inferir_fuero(organismo, pjn_data.get("jurisdiccion",""), oral_data.get("objeto_principal","")),
            "anio":              pjn_data.get("anio",""),
            "pendientes_inicio": pjn_data.get("pendientes_inicio") or 0,
            "pendientes_cierre": pend_cierre,
            "agregadas":         pjn_data.get("agregadas") or 0,
            "dictadas_def":      dict_def,
            "dictadas_inter":    pjn_data.get("dictadas_inter") or pjn_data.get("dictadas_interlocutorias") or 0,
            "ingresos":          pjn_data.get("ingresos") or 0,
            "resueltos":         pjn_data.get("resueltos") or oral_resueltas,
            "clearance_rate":    pjn_data.get("clearance_rate") or oral_data.get("clearance_rate") or 0,
            "disposition_time":  pjn_data.get("disposition_time") or oral_data.get("disposition_time") or 0,
            "total_causas_oral": oral_total,
            "mora_2anios":       oral_data.get("mora_2anios"),
            "pct_mora":          oral_data.get("pct_mora"),
            "objeto_principal":  oral_data.get("objeto_principal",""),
            "vs_wjp_civil":    round((pjn_data.get("clearance_rate") or oral_data.get("clearance_rate") or 0) / 100, 3),
            "gap_wjp_civil":   round((pjn_data.get("clearance_rate") or oral_data.get("clearance_rate") or 0) / 100 - WJP_CIVIL_BENCH, 3),
            "vs_cepej_cr":     f"{'OK' if (pjn_data.get('clearance_rate') or oral_data.get('clearance_rate') or 0) >= CEPEJ_CR_BENCH else 'BAJO'}",
            "vs_cepej_dt":     (lambda dt: "—" if not dt else ("OK" if dt <= CEPEJ_DT_BENCH else "ALTO"))(pjn_data.get('disposition_time') or oral_data.get('disposition_time') or 0),
        }

        mag = buscar_magistrado(organismo, mags)
        mag = {**mag, "magistrado_fuente": ""} if mag is SIN_JUEZ else {
            **mag, "magistrado_fuente": "Padrón vigente de magistrados (datos.jus.gob.ar)"}
        mag.update(buscar_juez_provincial(organismo, guia_provincial) or {})
        mag["motivo_sin_titular"] = "" if mag["magistrado"] else motivo_sin_titular(normalizar(organismo))

        r.update({
            **mag,
            "vacante":          vacs.get(key, {}).get("vacante", mag["vacante"]),
            "concurso_activo":  vacs.get(key, {}).get("concurso_activo", False),
            "concurso_numero":  vacs.get(key, {}).get("concurso_numero",""),
        })

        # FIX #2: flag bool puro — no depende de emoji para contar "sin datos"
        r["sin_datos_estadisticos"] = not bool(
            r.get("pendientes_cierre", 0) or
            r.get("dictadas_def", 0) or
            r.get("total_causas_oral", 0) or
            r.get("clearance_rate", 0)
        )

        r["muestra_insuficiente"] = es_muestra_insuficiente(oral_total, pjn_data)

        ira, semaforo = calcular_ira(r)
        r["ira_score"]    = ira
        r["ira_semaforo"] = semaforo

        # FIX C: descartar artefactos del parseo CSV (registros sin nombre real)
        org_lc = organismo.strip().lower()
        if not org_lc or len(organismo.strip()) < 6:
            continue
        if org_lc in {"primera instancia", "segunda instancia", "cámara", "camara",
                      "penal", "civil", "laboral", "comercial", "(**)", "penal "}:
            continue
        if org_lc.startswith(("referencia:", "(**)")):
            continue

        juzgados_final[organismo] = r

    # ── 6. Guardar ──
    lista = sorted(juzgados_final.values(), key=lambda x: x.get("juzgado",""))
    log.info(f"\n=== RESULTADO: {len(lista)} juzgados ===")

    OUT_JSON.write_text(json.dumps(lista, ensure_ascii=False, indent=2, default=str),
                        encoding="utf-8")
    log.info(f"  → {OUT_JSON}")

    df_out = pd.DataFrame(lista)
    df_out.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
    log.info(f"  → {OUT_CSV}")

    # FIX #2: contar usando bool puro — sin comparar emojis (falla en consola Windows cp1252)
    con_sin_datos    = sum(1 for r in lista if r.get("sin_datos_estadisticos"))
    con_datos        = [r for r in lista if not r.get("sin_datos_estadisticos") and not r.get("muestra_insuficiente")]
    con_ira_rojo     = sum(1 for r in con_datos if r.get("ira_score", 0) >= 60)
    con_ira_amarillo = sum(1 for r in con_datos if 30 <= r.get("ira_score", 0) < 60)
    con_ira_verde    = len(con_datos) - con_ira_rojo - con_ira_amarillo
    con_mag          = sum(1 for r in lista if r.get("magistrado"))
    con_oral         = sum(1 for r in lista if r.get("total_causas_oral", 0) > 0)
    con_pjn          = sum(1 for r in lista if r.get("pendientes_cierre", 0) > 0 or r.get("dictadas_def", 0) > 0)

    log.info(
        "\n=================================================="
        f"\n  Juzgados totales        : {len(lista)}"
        f"\n  Con datos oralidad      : {con_oral}"
        f"\n  Con datos PJN CSV/JSON  : {con_pjn}"
        f"\n  Con magistrado cruzado  : {con_mag}"
        f"\n  IRA Alto riesgo  (>=60) : {con_ira_rojo}"
        f"\n  IRA Riesgo medio (>=30) : {con_ira_amarillo}"
        f"\n  IRA Normal       (<30)  : {con_ira_verde}"
        f"\n  IRA (sin datos)         : {con_sin_datos}"
        "\n=================================================="
        f"\n  Salida: {OUT_JSON}"
        f"\n  Salida: {OUT_CSV}"
        "\n=================================================="
    )


if __name__ == "__main__":
    main()
