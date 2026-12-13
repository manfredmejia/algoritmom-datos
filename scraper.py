# -*- coding: utf-8 -*-
"""
ALGORITMOM V18 - SCRAPER AUTOMATIZADO DE RESULTADOS COLOMBIA
Archivo: scraper.py
"""

import json
import os
import re
from datetime import datetime, timedelta
import requests
from bs4 import BeautifulSoup


def obtener_hora_colombia():
    """Retorna la fecha y hora actual en zona horaria de Colombia (UTC-5)."""
    return datetime.utcnow() - timedelta(hours=5)


ANO_ACTUAL = str(obtener_hora_colombia().year)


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
    """Retorna (hora, minuto) minima oficial en que juega el sorteo en Colombia."""
    s_norm = normalizar(sorteo)
    dia_sem = fecha_dt.weekday()
    festivo = es_festivo_colombia(fecha_dt)

    if "DORADO MANANA" in s_norm:
        return (10, 50)
    if "CAFETERITO TARDE" in s_norm or "SINUANO DIA" in s_norm:
        return (12, 0)
    if "CHONTICO DIA" in s_norm or "PAISITA DIA" in s_norm:
        return (13, 0)
    if "DORADO TARDE" in s_norm:
        return (15, 25)
    if "ASTRO SOL" in s_norm:
        return (16, 0)
    if "PAISITA NOCHE" in s_norm:
        return (20, 0) if (dia_sem == 6 or festivo) else (18, 0)
    if "CHONTICO NOCHE" in s_norm:
        if dia_sem == 5:
            return (22, 0)
        if dia_sem == 6 or festivo:
            return (20, 0)
        return (19, 0)
    if "CAFETERITO NOCHE" in s_norm:
        return (22, 0)
    if "ASTRO LUNA" in s_norm:
        return (20, 30) if (dia_sem == 6 or festivo) else (22, 45)
    return (22, 25)


def aplicar_candado_horario(sorteo, fecha_str, ahora_col):
    """
    Candado Horario Anti-Adelanto:
    Impide estampar la fecha de hoy sobre sorteos que aun no han jugado
    o que no juegan los domingos (como Dorado Manana y Dorado Tarde).
    """
    try:
        dt_fecha = datetime.strptime(fecha_str, "%Y-%m-%d")
        if dt_fecha.date() > ahora_col.date():
            dt_fecha = ahora_col

        s_norm = normalizar(sorteo)
        if ("DORADO MANANA" in s_norm or "DORADO TARDE" in s_norm) and dt_fecha.weekday() == 6:
            dt_fecha = dt_fecha - timedelta(days=1)

        if dt_fecha.date() == ahora_col.date():
            h_min, m_min = obtener_hora_minima_sorteo(sorteo, dt_fecha)
            dt_corte = dt_fecha.replace(hour=h_min, minute=m_min, second=0, microsecond=0)
            if ahora_col < dt_corte:
                dt_prev = dt_fecha - timedelta(days=1)
                return ajustar_fecha_segun_dia_oficial(sorteo, dt_prev.strftime("%Y-%m-%d"))

        return ajustar_fecha_segun_dia_oficial(sorteo, dt_fecha.strftime("%Y-%m-%d"))
    except Exception:
        return fecha_str


def extraer_fecha_de_encabezado_texto(texto):
    match_texto = re.search(
        r"(\d{1,2})\s*(?:DE|DEL)?\s*([A-Z]+)\s*(?:DE|DEL)?\s*(\d{4})",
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
    elem_prev = tarjeta.find_previous(["p", "div", "h1", "h2", "h3", "section", "header"])
    while elem_prev:
        txt_prev = elem_prev.get_text(" ", strip=True)
        fecha_hallada = extraer_fecha_de_encabezado_texto(txt_prev)
        if fecha_hallada:
            return fecha_hallada
        elem_prev = elem_prev.find_previous(["p", "div", "h1", "h2", "h3", "section", "header"])
    return fecha_defecto


def identificar_sorteo(texto):
    txt_norm = normalizar(texto)
    for clave, nombre_oficial in REGLAS_LOTERIAS:
        if clave in txt_norm:
            return nombre_oficial
    return None


def extraer_cifra_4(texto):
    # 1. Eliminar fechas, horas y numeros de serie para no confundirlos con el premio
    texto_limpio = re.sub(
        r"\b\d{1,2}\s*(?:de|del)?\s*[a-záéíóú]+\s*(?:de|del)?\s*\d{4}\b",
        " ",
        texto,
        flags=re.IGNORECASE,
    )
    texto_limpio = re.sub(r"\b\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}\b", " ", texto_limpio)
    texto_limpio = re.sub(r"\b\d{4}[/.-]\d{1,2}[/.-]\d{1,2}\b", " ", texto_limpio)
    texto_limpio = re.sub(r"\b\d{1,2}:\d{2}(?::\d{2})?\b", " ", texto_limpio)
    texto_limpio = re.sub(r"serie\s*[:#-]?\s*\d+", " ", texto_limpio, flags=re.IGNORECASE)

    # 2. Buscar bloque continuo de 4 digitos (ej. "3046")
    bloques = re.findall(r"\b(\d{4})\b", texto_limpio)
    bloques_validos = [b.strip() for b in bloques if b.strip() != ANO_ACTUAL]
    if bloques_validos:
        return bloques_validos[0]

    # 3. Buscar 4 digitos separados por espacios, guiones o etiquetas HTML (ej. "4 - 8 - 2 - 1")
    match_separados = re.search(
        r"(?<!\d)(\d)[\s\-–—|/]+(\d)[\s\-–—|/]+(\d)[\s\-–—|/]+(\d)(?!\d)",
        texto_limpio,
    )
    if match_separados:
        cifra_unida = "".join(match_separados.groups())
        if cifra_unida != ANO_ACTUAL:
            return cifra_unida

    return None


def ajustar_fecha_segun_dia_oficial(sorteo, fecha_str):
    if sorteo in DIAS_OFICIALES_LOTERIAS:
        dias_permitidos = DIAS_OFICIALES_LOTERIAS[sorteo]
        try:
            dt = datetime.strptime(fecha_str, "%Y-%m-%d")
            if dt.weekday() not in dias_permitidos or es_festivo_colombia(dt) or dt.weekday() == 6:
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


def extraer_resultados_chancehoy():
    resultados = []
    url = "https://www.chancehoy.com/"
    headers = {"User-Agent": "Mozilla/5.0"}
    ahora_col = obtener_hora_colombia()

    try:
        res = requests.get(url, headers=headers, timeout=12)
        if res.status_code == 200:
            soup = BeautifulSoup(res.text, "html.parser")
            txt_pagina = soup.get_text(" ", strip=True)
            fecha_global = extraer_fecha_de_encabezado_texto(txt_pagina) or ahora_col.strftime("%Y-%m-%d")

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

                if sorteo == "Chontico Día":
                    print(f"[DEBUG CHANCEHOY - Chontico Día] Fecha: {fecha_real} | Cifra: {cifra_4} | Texto: '{txt_tarjeta[:90]}'")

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

            print(f"[CHANCEHOY] Tarjetas evaluadas: {len(tarjetas)} | Capturados válidos: {len(resultados)}")
        else:
            print(f"[CHANCEHOY] Respuesta HTTP {res.status_code}")
    except Exception as e:
        print(f"[CHANCEHOY WARNING] {e}")

    return resultados


def _parsear_ganarchance_url(url, fecha_forzada=None, ahora_col=None):
    capturados = []
    if ahora_col is None:
        ahora_col = obtener_hora_colombia()

    headers = {"User-Agent": "Mozilla/5.0"}
    res = requests.get(url, headers=headers, timeout=12)
    if res.status_code != 200:
        print(f"[GANARCHANCE] {url} -> HTTP {res.status_code}")
        return capturados

    soup = BeautifulSoup(res.text, "html.parser")
    txt_pagina = soup.get_text(" ", strip=True)
    fecha_pagina = fecha_forzada or extraer_fecha_de_encabezado_texto(txt_pagina) or ahora_col.strftime("%Y-%m-%d")

    items = soup.find_all("div", class_="flex-item")
    for item in items:
        elem_nombre = item.find("div", class_="nombre")
        nombre_txt = elem_nombre.get_text(" ", strip=True) if elem_nombre else item.get_text(" ", strip=True)

        sorteo_oficial = identificar_sorteo(nombre_txt)
        if not sorteo_oficial:
            continue

        txt_item = item.get_text(" ", strip=True)
        elem_numero = item.find("div", class_="numero")
        cifra = extraer_cifra_4(elem_numero.get_text(" ", strip=True)) if elem_numero else None

        # Respaldo: buscar en todo el contenedor si no estaba en div.numero
        if not cifra:
            txt_sin_nombre = txt_item.replace(nombre_txt, " ", 1)
            cifra = extraer_cifra_4(txt_sin_nombre)

        if sorteo_oficial == "Chontico Día":
            print(f"[DEBUG GANARCHANCE - Chontico Día] Cifra: {cifra} | Texto: '{txt_item[:90]}'")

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

    print(f"[GANARCHANCE] {url} -> Items: {len(items)} | Capturados válidos: {len(capturados)}")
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
