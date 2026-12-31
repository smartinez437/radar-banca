"""Lee los boletines descargados de la Superintendencia de Bancos y guarda tablas largas en datos/."""
import io
import re
import sys
import warnings
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd
from python_calamine import CalamineWorkbook

warnings.filterwarnings("ignore", category=DeprecationWarning)
RAIZ = Path(__file__).resolve().parents[1]
CRUDOS, DATOS = RAIZ / "datos/crudos", RAIZ / "datos"
SISTEMA = "SISTEMA"

# Cuentas de balance que usa el proyecto, además de las de cartera (sql/cuentas.csv).
BALANCE = ["1", "11", "14", "1499", "2", "21", "2101", "2102", "2103", "210305", "210310", "3"]
# Cuentas del estado de pérdidas y ganancias: gastos (4x) e ingresos (5x), acumuladas desde enero.
RESULTADOS = ["41", "42", "43", "44", "45", "46", "47", "48", "51", "52", "53", "54", "55", "56"]

# Indicadores que publica la fuente. Solo sirven para comprobar los que se calculan con SQL.
OFICIALES = {
    ("INDIC CARTERA", 2, "Morosidad Total"): "morosidad",
    ("INDIC CARTERA", 2, "COBERTURA TOTAL CARTERA"): "cobertura",
    ("INDIC CARTERA", 2, "MOROSIDAD DE CRÉDITO PRODUCTIVO NUEVO"): "morosidad_productivo",
    ("INDIC CARTERA", 2, "MOROSIDAD DE CRÉDITO DE CONSUMO"): "morosidad_consumo",
    ("INDIC CARTERA", 2, "MOROSIDAD DE CRÉDITO INMOBILIARIO Y DE VIVIENDA DE INTERES PÚBLICO"): "morosidad_vivienda",
    ("INDIC CARTERA", 2, "MOROSIDAD DE CRÉDITO DE MICROCRÉDITO"): "morosidad_microcredito",
    ("INDICAD", 0, "FONDOS DISPONIBLES / TOTAL DEPOSITOS A CORTO PLAZO"): "liquidez",
    ("INDICAD", 0, "ROE"): "roe",
    ("INDICAD", 0, "ROA"): "roa",
    ("INDICAD", 0, "GASTOS DE OPERACIÓN/ MARGEN NETO FINANCIERO"): "gasto_margen",
    ("INDICAD", 0, "SOLVENCIA"): "solvencia",  # se toma de la fuente: el balance no trae los activos ponderados por riesgo
}


def codigo(valor) -> str:
    """Las cuentas llegan como texto o como número: 1401.0 y '1401 ' son la misma."""
    return str(int(valor)) if isinstance(valor, float) else str(valor).strip()


def abrir(ruta: Path) -> CalamineWorkbook:
    with zipfile.ZipFile(ruta) as z:
        nombre = next(n for n in z.namelist() if n.lower().endswith(".xlsx"))
        return CalamineWorkbook.from_filelike(io.BytesIO(z.read(nombre)))


def hoja(libro, nombre):
    return libro.get_sheet_by_name(nombre).to_python()


def fechas(filas) -> dict[int, object]:
    """Columnas con fecha. La fila de encabezado cambia de lugar según la hoja."""
    fila = next(f for f in filas[:12] if sum(hasattr(v, "year") for v in f) > 5)
    return {i: v for i, v in enumerate(fila) if hasattr(v, "year")}


def cuentas_balance() -> set[str]:
    de = lambda archivo: pd.read_csv(RAIZ / "sql" / archivo, dtype=str)["cuenta"]
    return {*BALANCE, *de("cuentas.csv"), *de("tramos.csv")}


def hojas() -> tuple:
    """Hoja de la serie, hoja del boletín mensual y cuentas que se leen de ambas."""
    return ("BAL", "BALANCE", cuentas_balance()), ("PYG", "PYG", set(RESULTADOS))


def serie(ruta: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    libro = abrir(ruta)
    filas = hoja(libro, "BAL")
    entidad = SISTEMA if ruta.name.startswith("Total") else str(filas[1][0]).strip()
    saldos = []
    for nombre, _, quiero in hojas():
        filas = hoja(libro, nombre)
        dias = fechas(filas)
        saldos += [
            (entidad, codigo(f[0]), dias[i], float(f[i]))
            for f in filas if f[0] != "" and codigo(f[0]) in quiero
            for i in dias if isinstance(f[i], (int, float))
        ]
    oficiales = []
    for (h, columna, titulo), indicador in OFICIALES.items():
        filas = hoja(libro, h)
        dias = fechas(filas)
        fila = next(f for f in filas if str(f[columna]).strip() == titulo)
        oficiales += [(entidad, indicador, dias[i], float(fila[i])) for i in dias if isinstance(fila[i], (int, float))]
    return (
        pd.DataFrame(saldos, columns=["entidad", "cuenta", "fecha", "saldo"]),
        pd.DataFrame(oficiales, columns=["entidad", "indicador", "fecha", "valor"]),
    )


def boletin(ruta: Path) -> pd.DataFrame:
    """Balance y resultados de un solo mes con todos los bancos: es otra publicación, sirve para contrastar."""
    libro = abrir(ruta)
    return pd.concat([mes(hoja(libro, nombre), quiero) for _, nombre, quiero in hojas()], ignore_index=True)


def mes(filas, quiero) -> pd.DataFrame:
    n = next(i for i, f in enumerate(filas) if str(f[0]).strip() == "CÓDIGO")
    corte = next(v for f in filas[:n] for v in f if hasattr(v, "year") or re.match(r"\d\d/\d\d/\d{4}", str(v)))
    corte = pd.to_datetime(corte, dayfirst=True) if isinstance(corte, str) else pd.Timestamp(corte)
    datos = [
        (str(filas[n][j]).strip(), codigo(f[0]), corte.date(), float(f[j]))
        for f in filas[n + 1:] if f[0] != "" and codigo(f[0]) in quiero
        for j in range(2, len(f)) if isinstance(f[j], (int, float)) and str(filas[n][j]).strip()
    ]
    return pd.DataFrame(datos, columns=["columna", "cuenta", "fecha", "saldo"])


def main() -> None:
    zips = sorted(CRUDOS.glob("*.zip"))
    series = [z for z in zips if "Series" in z.name]
    if len(series) != 24:
        sys.exit(f"Se esperaban 24 archivos de series en {CRUDOS} y hay {len(series)}. Ver datos/LEEME.md")
    with ProcessPoolExecutor(4) as ex:
        partes = list(ex.map(serie, series))
    saldos = pd.concat([p[0] for p in partes], ignore_index=True)
    saldos = saldos[saldos["saldo"] != 0]
    saldos.to_parquet(DATOS / "saldos.parquet", index=False, compression="zstd")
    pd.concat([p[1] for p in partes], ignore_index=True).to_parquet(DATOS / "oficiales.parquet", index=False, compression="zstd")
    boletin(next(z for z in zips if "BOLET" in z.name.upper())).to_parquet(DATOS / "boletin.parquet", index=False, compression="zstd")
    print(f"{len(saldos):,} saldos de {saldos['entidad'].nunique()} entidades, hasta {saldos['fecha'].max()}")


if __name__ == "__main__":
    main()
