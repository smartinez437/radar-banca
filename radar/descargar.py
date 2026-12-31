"""Busca en el portal de la Superintendencia de Bancos un mes más nuevo que el de datos/ y lo descarga a datos/crudos/.

El portal solo responde a conexiones que admite (desde los servidores de GitHub no contesta), así que
esta parte corre en una computadora. Usa la misma lista de archivos que muestra la página, uno a la vez y con pausas.
"""
import http.cookiejar
import json
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
import zipfile
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
CRUDOS = RAIZ / "datos/crudos"
PORTAL = "https://www.superbancos.gob.ec/estadisticas/portalestudios/"
MESES = {m: i for i, m in enumerate("ENE FEB MAR ABR MAY JUN JUL AGO SEP OCT NOV DIC".split(), 1)} | {"SET": 9}
BANCOS = 23
PAUSA = 45  # segundos entre archivos: el portal corta la conexión si se le pide mucho seguido
ESPERAS = (120, 600)  # segundos antes de cada reintento


class Lector(HTMLParser):
    """Guarda los atributos de las etiquetas que llevan data-*."""

    def __init__(self, html: str):
        super().__init__()
        self.etiquetas = []
        self.feed(html)

    def handle_starttag(self, _, atributos):
        d = {k: v or "" for k, v in atributos}
        if any(k.startswith("data-") for k in d):
            self.etiquetas.append(d)


def plano(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if not unicodedata.combining(c)).upper()


def mes_de(nombre: str) -> tuple[int, int] | None:
    """'11. BOLETÍN BANCOS NOVIEMBRE 2026' y 'Total Series Bancos Privados NOV 2026' son (2026, 11)."""
    for palabra, anio in re.findall(r"([A-Z]+)[\s_.-]+(20\d\d)", plano(nombre)):
        if palabra[:3] in MESES:
            return int(anio), MESES[palabra[:3]]
    return None


def entradas(html: str) -> list[dict]:
    """Archivos y carpetas de una respuesta. 'pf' es el enlace a la carpeta anterior."""
    salida = []
    for e in Lector(html).etiquetas:
        clases = e.get("class", "").split()
        if "entry" in clases and "pf" not in clases and e.get("data-id"):
            salida.append({"id": e["data-id"], "nombre": e.get("data-name", ""), "carpeta": "folder" in clases})
    return salida


def ruta(archivo: dict) -> Path:
    return CRUDOS / (re.sub(r'[<>:"/\\|?*]', "_", archivo["nombre"]).strip() + ".zip")


class Pagina:
    """Una página del portal con su lista de archivos."""

    def __init__(self, nombre: str):
        self.url = f"{PORTAL}{nombre}/"
        self.web = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.web.addheaders = [("User-Agent", "radar-banca/1.0 (proyecto con datos publicos)"), ("Referer", self.url)]
        html = self.pedir(self.url).decode("utf-8", "replace")
        clave = re.search(r'"refresh_nonce":"(\w+)"', html)
        modulo = next((e for e in Lector(html).etiquetas if e.get("data-token") and e.get("data-drive-id")), None)
        if not clave or not modulo:
            sys.exit(f"{self.url} cambió: no se encuentra la lista de archivos.")
        self.clave = clave[1]
        self.modulo = {"drive_id": modulo["data-drive-id"], "account_id": modulo["data-account-id"], "listtoken": modulo["data-token"]}

    def pedir(self, url: str, datos: dict | None = None) -> bytes:
        cuerpo = urllib.parse.urlencode(datos).encode() if datos else None
        for espera in (*ESPERAS, None):
            try:
                with self.web.open(url, cuerpo, timeout=120) as r:
                    return r.read()
            except OSError as e:
                if espera is None:
                    sys.exit(f"El portal no respondió después de {len(ESPERAS) + 1} intentos: {e}")
                time.sleep(espera)

    def lista(self, carpeta: str = "") -> list[dict]:
        r = self.pedir(f"{PORTAL}wp-admin/admin-ajax.php", {
            **self.modulo, "id": carpeta, "action": "shareonedrive-get-filelist", "_ajax_nonce": self.clave,
            "sort": "name:desc", "mobile": "false", "query": "", "page_url": self.url})
        return entradas(json.loads(r)["html"])

    def bajar(self, archivo: dict) -> None:
        consulta = urllib.parse.urlencode({"action": "shareonedrive-download", "id": archivo["id"], **self.modulo})
        destino = ruta(archivo)
        parcial = destino.with_suffix(".parcial")
        parcial.write_bytes(self.pedir(f"{PORTAL}wp-admin/admin-ajax.php?{consulta}"))
        if not zipfile.is_zipfile(parcial):
            sys.exit(f"{archivo['nombre']} no llegó como zip.")
        parcial.replace(destino)


def carpeta_del_anio(pagina: Pagina, anio: int) -> list[dict]:
    c = next((e for e in pagina.lista() if e["carpeta"] and str(anio) in e["nombre"]), None)
    return pagina.lista(c["id"]) if c else []


def completo(series: list[dict], boletines: list[dict], mes: tuple[int, int]) -> list[dict] | None:
    """Los 25 archivos del mes, o None si la Superintendencia todavía no los publica todos."""
    del_mes = [a for a in series if not a["carpeta"] and mes_de(a["nombre"]) == mes]
    total = [a for a in del_mes if a["nombre"].startswith("Total Series")]
    bancos = [a for a in del_mes if a["nombre"].startswith("Series")]
    boletin = [a for a in boletines if not a["carpeta"] and mes_de(a["nombre"]) == mes and "BOLETIN" in plano(a["nombre"])]
    if len(bancos) > BANCOS:
        sys.exit(f"Hay {len(bancos)} bancos y se esperaban {BANCOS}: revisar sql/bancos.csv.")
    return total + bancos + boletin if (len(total), len(bancos), len(boletin)) == (1, BANCOS, 1) else None


def siguiente(anio: int, mes: int) -> tuple[int, int]:
    return (anio, mes + 1) if mes < 12 else (anio + 1, 1)


def buscar(ultimo: date) -> tuple[tuple[int, int], list[tuple[Pagina, dict]]] | None:
    """El mes más nuevo que esté completo y sea posterior a `ultimo`."""
    if siguiente(ultimo.year, ultimo.month) >= (date.today().year, date.today().month):
        return None  # el mes que sigue todavía no termina: no hay nada que preguntar
    p_series, p_boletin = Pagina("bancos-2"), Pagina("bancos")
    for anio in sorted({date.today().year, siguiente(ultimo.year, ultimo.month)[0]}, reverse=True):
        series = carpeta_del_anio(p_series, anio)
        for c in [e for e in series if e["carpeta"] and "ENTIDAD" in plano(e["nombre"])]:
            series = series + p_series.lista(c["id"])
        boletines = carpeta_del_anio(p_boletin, anio)
        meses = {mes_de(a["nombre"]) for a in series} - {None}
        for mes in sorted((m for m in meses if m > (ultimo.year, ultimo.month)), reverse=True):
            if archivos := completo(series, boletines, mes):
                return mes, [(p_boletin if "BOLETIN" in plano(a["nombre"]) else p_series, a) for a in archivos]
    return None


def bajar(archivos: list[tuple[Pagina, dict]]) -> None:
    """Descarga lo que falte. Si el portal corta a la mitad, el próximo intento sigue desde ahí."""
    CRUDOS.mkdir(parents=True, exist_ok=True)
    quiero = {ruta(a) for _, a in archivos}
    for viejo in {*CRUDOS.glob("*.zip"), *CRUDOS.glob("*.parcial")} - quiero:
        viejo.unlink()
    faltan = [(p, a) for p, a in archivos if not ruta(a).exists()]
    for i, (pagina, archivo) in enumerate(faltan):
        if i:
            time.sleep(PAUSA)
        print(f"{len(archivos) - len(faltan) + i + 1}/{len(archivos)} {archivo['nombre']}", flush=True)
        pagina.bajar(archivo)
