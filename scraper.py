# -*- coding: utf-8 -*-
"""
ALGORITMOM V18 - SCRAPER AUTOMATIZADO DE RESULTADOS COLOMBIA
Archivo: scraper.py
Actualizacion Optima V18:
- Candado Horario Anti-Adelanto (UTC-5 Colombia) con horarios reales L-S y Dom/Festivos.
- Tolerancia ampliada de festivos y Semana Santa (+/- 3 dias habiles).
- Extractor dual (selectores clasicos + escaner estructural DOM para ganarchance y chancehoy).
- Sanitizacion automatica del ano en curso y ordenamiento descendente.
"""

import json
import os
import re
import time
from datetime import datetime, timedelta
import requests
from bs4 import BeautifulSoup


def obtener_hora_colombia():
    """Retorna la fecha y hora actual en zona horaria de Colombia (UTC-5)."""
    return datetime.utcnow() - timedelta(hours=5)


ANO_ACTUAL = str(obtener_hora_colombia().year)
AÑO_ACTUAL = ANO_ACTUAL


def calcular_pascua(anio):
    a = anio % 19
    b = anio // 100
    c = anio % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    dia = ((h + l - 7 * m + 114) % 31) + 1
    return datetime(anio, mes, dia)


def es_festivo_colombia(fecha_dt):
    anio = fecha_dt.year
    mes = fecha_dt.month
    dia = fecha_dt.day
    fijos = [(1, 1), (5, 1), (7, 20), (8, 7), (12, 8), (12, 25)]
    if (mes, dia) in fijos:
        return True
    pascua = calcular_pascua(anio)
    if fecha_dt.date() in [(pascua - timedelta(days=3)).date(), (pascua - timedelta(days=2)).date()]:
        return True
    emiliani_fijos = [(1, 6), (3, 19), (6, 29), (8, 15), (10, 12), (11, 1), (11, 11)]
    for m, d in emiliani_fijos:
        f_orig = datetime(anio, m, d)
        f_festivo = f_orig + timedelta(days=(7 - f_orig.weekday()) % 7)
        if fecha_dt.date() == f_festivo.date():
            return True
    for offset in [43, 64, 71]:
        if fecha_dt.date() == (pascua + timedelta(days=offset)).date():
            return True
    return False


REGLAS_LOTERIAS = [
    ("CHONTICO DIA", "Chontico Día"),
    ("CHONTICO NOCHE", "Chontico Noche"),
    ("DORADO MAÑANA", "Dorado Mañana"),
    ("DORADO MANANA", "Dorado Mañana"),
    ("DORADO TARDE", "Dorado Tarde"),
    ("PAISITA DIA", "Paisita Día"),
    ("PAISITA NOCHE", "Paisita Noche"),
    ("CAFETERITO TARDE", "Cafeterito Tarde"),
    ("CAFETERITO NOCHE", "Cafeterito Noche"),
    ("SINUANO DIA", "Sinuano Día"),
    ("SUPER ASTRO SOL", "Astro Sol"),
    ("ASTRO SOL", "Astro Sol"),
    ("SUPER ASTRO LUNA", "Astro Luna"),
    ("ASTRO LUNA", "Astro Luna"),
    ("LOTERIA DEL VALLE", "VALLE"),
    ("LOTERIA VALLE", "VALLE"),
    ("VALLE", "VALLE"),
    ("LOTERIA DE MANIZALES", "MANIZALES"),
    ("MANIZALES", "MANIZALES"),
    ("LOTERIA DEL META", "META"),
    ("META", "META"),
    ("TOLIMA", "TOLIMA"),
    ("BOGOTA", "BOGOTA"),
    ("BOGOTÁ", "BOGOTA"),
    ("LOTERIA DE QUINDIO", "QUINDIO"),
    ("QUINDÍO", "QUINDIO"),
    ("MEDELLIN", "MEDELLIN"),
    ("MEDELLÍN", "MEDELLIN"),
    ("HUILA", "HUILA"),
    ("RISARALDA", "RISARALDA"),
    ("CRUZ ROJA", "CRUZ ROJA"),
    ("CUNDINAMARCA", "CUNDINAMARCA"),
    ("SANTANDER", "SANTANDER"),
    ("CAUCA", "CAUCA"),
    ("BOYACA", "BOYACA"),
    ("BOYACÁ", "BOYACA"),
]

DIAS_OFICIALES_LOTERIAS = {
    "CUNDINAMARCA": [0],
    "TOLIMA": [0],
    "CRUZ ROJA": [1],
    "HUILA": [1],
    "MANIZALES": [2],
    "META": [2],
    "VALLE": [2],
    "BOGOTA": [3],
    "QUINDIO": [3],
    "MEDELLIN": [4],
    "RISARALDA": [4],
    "SANTANDER": [4],
    "BOYACA": [5],
    "CAUCA": [5],
}

SORTEOS_SOLO_LUNES_A_SABADO = {
    "Dorado Mañana",
    "Dorado Tarde",
    "Astro Sol",
}

SIGNOS = [
    "ARIES", "TAURO", "GEMINIS", "CANCER", "LEO", "VIRGO",
    "LIBRA", "ESCORPIO", "ESCORPION", "SAGITARIO", "CAPRICORNIO", "ACUARIO", "PISCIS",
]

MESES = {
    "enero": "01", "febrero": "02", "marzo": "03", "abril": "04",
    "mayo": "05", "junio": "06", "julio": "07", "agosto": "08",
    "septiembre": "09", "octubre": "10", "noviembre": "11", "diciembre": "12",
}


def normalizar(txt):
    t = str(txt).strip().upper()
    for a, b in [("Á", "A"), ("É", "E"), ("Í", "I"), ("Ó", "O"), ("Ú", "U")]:
        t = t.replace(a, b)
    return t


def extraer_signo(texto):
    t_norm = normalizar(texto)
    for s in SIGNOS:
        if s in t_norm:
            return "ESCORPIO" if s == "ESCORPION" else s
    return None


def obtener_hora_minima_sorteo(sorteo, fecha_dt):
    """Retorna (hora, minuto) minima oficial en que juega cada sorteo en Colombia (UTC-5)."""
    s_norm = normalizar(sorteo)
    dia_sem = fecha_dt.weekday()
    festivo = es_festivo_colombia(fecha_dt)

    if "DORADO MANANA" in s_norm:
        return (10, 50)
    if "CAFETERITO TARDE" in s_norm:
        return (12, 0)
    if "CHONTICO DIA" in s_norm:
        return (13, 0)
    if "PAISITA DIA" in s_norm:
        return (14, 0) if (dia_sem == 6 or festivo) else (13, 0)
    if "SINUANO DIA" in s_norm:
        return (14, 25)
    if "ASTRO SOL" in s_norm:
        return (14, 30)
    if "DORADO TARDE" in s_norm:
        return (15, 25)
    if "PAISITA NOCHE" in s_norm:
        return (20, 0) if (dia_sem == 6 or festivo) else (18, 0)
    if "CHONTICO NOCHE" in s_norm:
        if dia_sem == 5:
            return (22, 0)
        if dia_sem == 6 or festivo:
            return (20, 0)
        return (19, 0)
    if "CAFETERITO NOCHE" in s_norm:
        return (21, 0) if (dia_sem == 6 or festivo) else (22, 0)
    if "ASTRO LUNA" in s_norm:
        return (20, 30) if (dia_sem == 6 or festivo) else (22, 42)
    return (22, 25)


def aplicar_candado_horario(sorteo, fecha_str, ahora_col):
    """
    Candado Horario Anti-Adelanto:
    - Impide estampar la fecha de hoy sobre sorteos que aun no han jugado.
    - Si un sorteo no juega domingos/festivos (Dorado Manana/Tarde, Astro Sol),
      retrocede al ultimo dia habil en que jugo.
    """
    try:
        dt_fecha = datetime.strptime(fecha_str, "%Y-%m-%d")
        if dt_fecha.date() > ahora_col.date():
            dt_fecha = ahora_col

        if sorteo in SORTEOS_SOLO_LUNES_A_SABADO:
            while dt_fecha.weekday() == 6 or es_festivo_colombia(dt_fecha):
                dt_fecha = dt_fecha - timedelta(days=1)

        if dt_fecha.date() == ahora_col.date():
            h_min, m_min = obtener_hora_minima_sorteo(sorteo, dt_fecha)
            dt_corte = dt_fecha.replace(hour=h_min, minute=m_min, second=0, microsecond=0)
            if ahora_col < dt_corte:
                dt_prev = dt_fecha - timedelta(days=1)
                if sorteo in SORTEOS_SOLO_LUNES_A_SABADO:
                    while dt_prev.weekday() == 6 or es_festivo_colombia(dt_prev):
                        dt_prev = dt_prev - timedelta(days=1)
                return ajustar_fecha_segun_dia_oficial(sorteo, dt_prev.strftime("%Y-%m-%d"))

        return ajustar_fecha_segun_dia_oficial(sorteo, dt_fecha.strftime("%Y-%m-%d"))
    except Exception:
        return fecha_str


def extraer_fecha_de_encabezado_texto(texto):
    match_texto = re.search(
        r"(\d{1,2})\s*(?:DE|DEL)?\s*([A-ZÁÉÍÓÚ]+)\s*(?:DE|DEL)?\s*(\d{4})",
        texto,
        re.IGNORECASE,
    )
    if match_texto:
        dia = match_texto.group(1).zfill(2)
        mes_nom = match_texto.group(2).lower()
        anio = match_texto.group(3)
        if mes_nom in MESES:
            return f"{anio}-{MESES[mes_nom]}-{dia}"

    match_num = re.search(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})\b", texto)
    if match_num:
        dia = match_num.group(1).zfill(2)
        mes = match_num.group(2).zfill(2)
        anio = match_num.group(3)
        if 1 <= int(mes) <= 12:
            return f"{anio}-{mes}-{dia}"

    return None


def obtener_fecha_de_tarjeta(tarjeta, fecha_defecto):
    elem_prev = tarjeta.find_previous(["p", "div", "h1", "h2", "h3", "h4", "section", "header"])
    pasos = 0
    while elem_prev and pasos < 15:
        txt_prev = elem_prev.get_text(" ", strip=True)
        fecha_hallada = extraer_fecha_de_encabezado_texto(txt_prev)
        if fecha_hallada:
            return fecha_hallada
        elem_prev = elem_prev.find_previous(["p", "div", "h1", "h2", "h3", "h4", "section", "header"])
        pasos += 1
    return fecha_defecto


def identificar_sorteo(texto):
    txt_norm = normalizar(texto)
    for clave, nombre_oficial in REGLAS_LOTERIAS:
        if clave in txt_norm:
            return nombre_oficial
    return None


def extraer_cifra_4(texto):
    """
    Extrae el resultado real de 4 digitos eliminando fechas, horas,
    numeros de sorteo/serie y el ano en curso (2026).
    """
    texto_limpio = re.sub(
        r"\b\d{1,2}\s*(?:de|del)?\s*[a-záéíóú]+\s*(?:de|del)?\s*\d{4}\b",
        " ",
        texto,
        flags=re.IGNORECASE,
    )
    texto_limpio = re.sub(r"\b\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}\b", " ", texto_limpio)
    texto_limpio = re.sub(r"\b\d{4}[/.-]\d{1,2}[/.-]\d{1,2}\b", " ", texto_limpio)
    texto_limpio = re.sub(r"\b\d{1,2}:\d{2}(?::\d{2})?\b", " ", texto_limpio)
    texto_limpio = re.sub(r"(?:sorteo|serie)\s*(?:no\.?|n°|#|:|-)?\s*\d+", " ", texto_limpio, flags=re.IGNORECASE)

    # 1. Bloques continuos de 4 digitos (ej. "4821")
    bloques = re.findall(r"\b(\d{4})\b", texto_limpio)
    bloques_validos = [b.strip() for b in bloques if b.strip() != ANO_ACTUAL]
    if bloques_validos:
        return bloques_validos[0]

    # 2. Cuatro digitos separados por etiquetas HTML, espacios o guiones (ej. "4 8 2 1" o "4 - 8 - 2 - 1")
    match_separados = re.search(
        r"(?<!\d)(\d)[\s\-–—|/.,]+(\d)[\s\-–—|/.,]+(\d)[\s\-–—|/.,]+(\d)(?!\d)",
        texto_limpio,
    )
    if match_separados:
        cifra_unida = "".join(match_separados.groups())
        if cifra_unida != ANO_ACTUAL:
            return cifra_unida

    return None


def ajustar_fecha_segun_dia_oficial(sorteo, fecha_str):
    """
    Ajusta la fecha de loterias principales con tolerancia de +/- 3 dias habiles
    para cubrir adelantos pre-festivos y traslados de Semana Santa o puentes.
    """
    if sorteo in DIAS_OFICIALES_LOTERIAS:
        dias_permitidos = DIAS_OFICIALES_LOTERIAS[sorteo]
        try:
            dt = datetime.strptime(fecha_str, "%Y-%m-%d")
            # Si cayo en un dia habil valido (ej. martes tras lunes festivo), verificar +/- 3 dias
            if dt.weekday() not in dias_permitidos or es_festivo_colombia(dt) or dt.weekday() == 6:
                # Revisar si un dia oficial de los ultimos 3 dias fue festivo y se traslado a dt
                for delta in range(1, 4):
                    dt_oficial_reciente = dt - timedelta(days=delta)
                    if dt_oficial_reciente.weekday() in dias_permitidos and es_festivo_colombia(dt_oficial_reciente):
                        dt_habil = dt_oficial_reciente + timedelta(days=1)
                        while es_festivo_colombia(dt_habil) or dt_habil.weekday() == 6:
                            dt_habil += timedelta(days=1)
                        return dt_habil.strftime("%Y-%m-%d")

                # Caso normal: retroceder al ultimo dia oficial
                for i in range(1, 8):
                    dt_prev = dt - timedelta(days=i)
                    if dt_prev.weekday() in dias_permitidos:
                        if es_festivo_colombia(dt_prev):
                            dt_siguiente = dt_prev + timedelta(days=1)
                            while es_festivo_colombia(dt_siguiente) or dt_siguiente.weekday() == 6:
                                dt_siguiente += timedelta(days=1)
                            return dt_siguiente.strftime("%Y-%m-%d")
                        return dt_prev.strftime("%Y-%m-%d")
        except Exception as e:
            print(f"[REAJUSTE FECHA ERROR] {e}")

    return fecha_str


def _headers_navegador():
    return {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "es-CO,es;q=0.9,en;q=0.8",
        "Cache-Control": "no-cache",
        "Pragma": "no-cache",
    }


def _escanear_bloques_genericos(soup, fecha_base, ahora_col, fecha_forzada=None):
    """
    Escaner estructural de respaldo: recorre tarjetas, filas de tabla y bloques
    que mencionen un sorteo conocido aunque la web cambie sus clases CSS.
    """
    encontrados = []
    claves_vistas = set()

    for nodo_texto in soup.find_all(string=True):
        txt = str(nodo_texto).strip()
        if len(txt) < 4 or len(txt) > 80:
            continue

        sorteo = identificar_sorteo(txt)
        if not sorteo:
            continue

        # Subir hasta encontrar el contenedor de la tarjeta o fila (max 4 niveles)
        contenedor = nodo_texto.parent
        cifra_hallada = None
        txt_bloque = ""

        for _ in range(4):
            if not contenedor or contenedor.name in ("body", "html", "main"):
                break
            txt_bloque = contenedor.get_text(" ", strip=True)
            if len(txt_bloque) <= 220:
                txt_sin_nombre = re.sub(re.escape(txt), " ", txt_bloque, count=1, flags=re.IGNORECASE)
                cifra_hallada = extraer_cifra_4(txt_sin_nombre)
                if cifra_hallada:
                    break
            contenedor = contenedor.parent

        if not cifra_hallada:
            continue

        cifra_hallada = str(cifra_hallada).strip()
        if len(cifra_hallada) != 4 or not cifra_hallada.isdigit() or cifra_hallada == ANO_ACTUAL:
            continue

        fecha_bruta = extraer_fecha_de_encabezado_texto(txt_bloque) or fecha_base
        if fecha_forzada:
            fecha_real = ajustar_fecha_segun_dia_oficial(sorteo, fecha_forzada)
        else:
            fecha_real = aplicar_candado_horario(sorteo, fecha_bruta, ahora_col)

        clave = f"{fecha_real}_{sorteo}"
        if clave in claves_vistas:
            continue

        if "Astro" in sorteo:
            signo = extraer_signo(txt_bloque)
            if signo:
                cifra_hallada = f"{cifra_hallada}-{signo}"
            else:
                continue

        encontrados.append({
            "fecha": fecha_real,
            "sorteo": sorteo,
            "resultado": cifra_hallada,
        })
        claves_vistas.add(clave)

    return encontrados


def extraer_resultados_chancehoy():
    resultados = []
    url = f"https://www.chancehoy.com/?_t={int(time.time())}"
    ahora_col = obtener_hora_colombia()

    try:
        res = requests.get(url, headers=_headers_navegador(), timeout=15)
        if res.status_code == 200:
            soup = BeautifulSoup(res.text, "html.parser")
            txt_pagina = soup.get_text(" ", strip=True)
            fecha_global = extraer_fecha_de_encabezado_texto(txt_pagina) or ahora_col.strftime("%Y-%m-%d")
            print(f"[CHANCEHOY] Fecha detectada: {fecha_global}")

            tarjetas = soup.find_all("a", class_="box-post")
            sorteos_fecha_procesados = set()

            for t in tarjetas:
                elem_titulo = t.find("p", class_="box-post-title")
                txt_titulo = (
                    elem_titulo.get_text(" ", strip=True)
                    if elem_titulo
                    else t.get_text(" ", strip=True)
                )

                sorteo = identificar_sorteo(txt_titulo)
                if not sorteo:
                    continue

                txt_tarjeta = t.get_text(" ", strip=True)
                fecha_bruta = extraer_fecha_de_encabezado_texto(txt_tarjeta) or obtener_fecha_de_tarjeta(t, fecha_global)
                fecha_real = aplicar_candado_horario(sorteo, fecha_bruta, ahora_col)

                clave_procesada = f"{fecha_real}_{sorteo}"
                if clave_procesada in sorteos_fecha_procesados:
                    continue

                cifra_4 = None
                for sel in ["p.box-post-number", "div.numero", "span.numero", "div.resultado", "strong", "b"]:
                    elem_num = t.select_one(sel)
                    if elem_num:
                        cifra_4 = extraer_cifra_4(elem_num.get_text(" ", strip=True))
                        if cifra_4:
                            break

                if not cifra_4:
                    txt_sin_titulo = txt_tarjeta.replace(txt_titulo, " ", 1)
                    cifra_4 = extraer_cifra_4(txt_sin_titulo)

                if cifra_4:
                    cifra_4 = str(cifra_4).strip()
                    if len(cifra_4) == 4 and cifra_4.isdigit() and cifra_4 != ANO_ACTUAL:
                        if "Astro" in sorteo:
                            signo = extraer_signo(txt_tarjeta)
                            if signo:
                                cifra_4 = f"{cifra_4}-{signo}"
                            else:
                                continue

                        resultados.append({
                            "fecha": fecha_real,
                            "sorteo": sorteo,
                            "resultado": cifra_4,
                        })
                        sorteos_fecha_procesados.add(clave_procesada)

            # Respaldo estructural por si cambio la estructura de tarjetas en chancehoy
            for item in _escanear_bloques_genericos(soup, fecha_global, ahora_col):
                clave = f"{item['fecha']}_{item['sorteo']}"
                if clave not in sorteos_fecha_procesados:
                    resultados.append(item)
                    sorteos_fecha_procesados.add(clave)

            print(f"[CHANCEHOY] Total capturados: {len(resultados)}")
        else:
            print(f"[CHANCEHOY] Estado HTTP {res.status_code}")
    except Exception as e:
        print(f"[CHANCEHOY WARNING] {e}")

    return resultados


def _parsear_ganarchance_url(url, fecha_forzada=None, ahora_col=None):
    capturados = []
    claves_vistas = set()
    if ahora_col is None:
        ahora_col = obtener_hora_colombia()

    sep = "&" if "?" in url else "?"
    url_fresca = f"{url}{sep}_t={int(time.time())}"

    res = requests.get(url_fresca, headers=_headers_navegador(), timeout=15)
    if res.status_code != 200:
        print(f"[GANARCHANCE] {url} -> HTTP {res.status_code}")
        return capturados

    soup = BeautifulSoup(res.text, "html.parser")
    txt_pagina = soup.get_text(" ", strip=True)
    fecha_pagina = fecha_forzada or extraer_fecha_de_encabezado_texto(txt_pagina) or ahora_col.strftime("%Y-%m-%d")

    # 1. Selector clasico div.flex-item
    items = soup.find_all("div", class_="flex-item")
    for item in items:
        elem_nombre = item.find("div", class_="nombre")
        nombre_txt = elem_nombre.get_text(" ", strip=True) if elem_nombre else item.get_text(" ", strip=True)

        sorteo_oficial = identificar_sorteo(nombre_txt)
        if not sorteo_oficial:
            continue

        txt_item = item.get_text(" ", strip=True)
        cifra = None
        for sel in ["div.numero", "span.numero", "p.numero", "div.resultado", "strong", "b"]:
            elem_num = item.select_one(sel)
            if elem_num:
                cifra = extraer_cifra_4(elem_num.get_text(" ", strip=True))
                if cifra:
                    break

        if not cifra:
            txt_sin_nombre = txt_item.replace(nombre_txt, " ", 1)
            cifra = extraer_cifra_4(txt_sin_nombre)

        if not cifra:
            continue

        cifra = str(cifra).strip()
        if len(cifra) != 4 or not cifra.isdigit() or cifra == ANO_ACTUAL:
            continue

        fecha_item = extraer_fecha_de_encabezado_texto(txt_item) or fecha_pagina
        if fecha_forzada:
            fecha_corregida = ajustar_fecha_segun_dia_oficial(sorteo_oficial, fecha_forzada)
        else:
            fecha_corregida = aplicar_candado_horario(sorteo_oficial, fecha_item, ahora_col)

        clave = f"{fecha_corregida}_{sorteo_oficial}"
        if clave in claves_vistas:
            continue

        if "Astro" in sorteo_oficial:
            signo = extraer_signo(txt_item)
            if signo:
                cifra = f"{cifra}-{signo}"
            else:
                continue

        capturados.append({
            "fecha": fecha_corregida,
            "sorteo": sorteo_oficial,
            "resultado": cifra,
        })
        claves_vistas.add(clave)

    # 2. Escaner estructural universal (captura resultados aunque ganarchance cambie clases CSS)
    for item in _escanear_bloques_genericos(soup, fecha_pagina, ahora_col, fecha_forzada=fecha_forzada):
        clave = f"{item['fecha']}_{item['sorteo']}"
        if clave not in claves_vistas:
            capturados.append(item)
            claves_vistas.add(clave)

    print(f"[GANARCHANCE] {url} -> Capturados: {len(capturados)}")
    return capturados


def rescate_emergencia_ganarchance(resultados_actuales):
    claves_ya_capturadas = {f"{r['fecha']}_{r['sorteo']}" for r in resultados_actuales}
    rescatados = []
    ahora_col = obtener_hora_colombia()
    ayer_str = (ahora_col - timedelta(days=1)).strftime("%Y-%m-%d")

    fuentes = [
        ("https://www.ganarchance.com/", None),
        ("https://www.ganarchance.com/resultados-de-ayer/", ayer_str),
    ]

    for url, fecha_forzada in fuentes:
        try:
            encontrados = _parsear_ganarchance_url(url, fecha_forzada=fecha_forzada, ahora_col=ahora_col)
            for item in encontrados:
                clave = f"{item['fecha']}_{item['sorteo']}"
                if clave not in claves_ya_capturadas:
                    rescatados.append(item)
                    claves_ya_capturadas.add(clave)
        except Exception as e:
            print(f"[RESCATE GANARCHANCE WARNING {url}] {e}")

    return rescatados


def sanitizar_y_limpiar_errados(memoria_dict):
    """Purgado automatico de resultados corruptos ('2026', ' 2026 ', etc.)."""
    memoria_limpia = {}
    for clave, item in memoria_dict.items():
        res = str(item.get("resultado", "")).strip()
        num_puro = res.split("-")[0].strip()
        anio_item = str(item.get("fecha", ""))[:4]
        if len(num_puro) != 4 or not num_puro.isdigit() or num_puro == ANO_ACTUAL or num_puro == anio_item:
            print(f"🗑️ Purgando registro corrupto: {item.get('sorteo')} - {item.get('fecha')} -> '{res}'")
            continue
        item["resultado"] = res
        memoria_limpia[clave] = item
    return memoria_limpia


def actualizar_sorteos_json():
    archivo = "sorteos.json"
    memoria_dict = {}

    if os.path.exists(archivo):
        try:
            with open(archivo, "r", encoding="utf-8") as f:
                datos_viejos = json.load(f)
                for item in datos_viejos:
                    if (
                        len(str(item.get("fecha"))) == 10
                        and item.get("resultado")
                        and item.get("sorteo") != "Sinuano Noche"
                    ):
                        clave = f"{item['fecha']}_{item['sorteo']}"
                        memoria_dict[clave] = item
        except Exception as e:
            print(f"[MEMORIA JSON ERROR] {e}")

    memoria_dict = sanitizar_y_limpiar_errados(memoria_dict)

    nuevos = extraer_resultados_chancehoy()
    rescatados = rescate_emergencia_ganarchance(nuevos)

    for item in nuevos + rescatados:
        clave = f"{item['fecha']}_{item['sorteo']}"
        memoria_dict[clave] = item

    lista_final = list(memoria_dict.values())
    lista_final.sort(key=lambda x: (x["fecha"], x["sorteo"]), reverse=True)

    with open(archivo, "w", encoding="utf-8") as f:
        json.dump(lista_final, f, ensure_ascii=False, indent=2)

    print(f"✅ Limpieza y actualizacion completadas. Total registros en sorteos.json: {len(lista_final)}")


if __name__ == "__main__":
    actualizar_sorteos_json()
