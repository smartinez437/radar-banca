"""Ejecuta los SQL sobre DuckDB, exige que la validación salga limpia y prepara los datos del tablero."""
import json
import sys
from pathlib import Path

import duckdb

RAIZ = Path(__file__).resolve().parents[1]
DESDE = "2015-01-31"
# Letra con que viaja cada dato en demo/datos.json.
MONTOS = {"p": "provisiones", "f": "fondos_disponibles", "d": "depositos_corto_plazo",
          "o": "depositos", "v": "depositos_vista", "z": "depositos_plazo", "g": "ganancia"}
RAZONES = {"roe": "roe", "roa": "roa", "s": "solvencia",
           # Con un margen negativo o casi nulo la división no informa.
           "k": "CASE WHEN margen_neto > 0 AND gasto_margen <= 3 THEN gasto_margen END"}
SEGMENTOS = ["productivo", "consumo", "vivienda", "microcredito", "educativo"]


def base() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute(f"SET file_search_path = '{RAIZ}'")
    for ruta in sorted((RAIZ / "sql").glob("*.sql")):
        con.execute(ruta.read_text())
    return con


def corto(v):
    """Miles de dólares: sin decimales desde 10 millones; por debajo, los justos para no mover los indicadores."""
    return None if v is None else round(v) if abs(v) >= 10_000 else round(v, 1) if abs(v) >= 1_000 else round(v, 2)


def exportar(con) -> dict:
    fechas = [f for (f,) in con.sql(f"SELECT DISTINCT fecha FROM indicador WHERE fecha >= '{DESDE}' ORDER BY 1").fetchall()]
    lugar = {f: i for i, f in enumerate(fechas)}
    bancos = {}
    orden = con.sql("""SELECT b.banco, b.grupo FROM banco b JOIN indicador i USING (banco)
                       WHERE i.fecha = (SELECT max(fecha) FROM indicador) ORDER BY i.cartera_bruta DESC""").fetchall()
    for banco, grupo in orden:
        vacio = lambda: [None] * len(fechas)
        bancos[banco] = {"grupo": grupo, **{c: {s: vacio() for s in SEGMENTOS} for c in "bit"},
                         **{c: vacio() for c in (*MONTOS, *RAZONES)}}
    for banco, f, *v in con.sql(f"""SELECT banco, fecha, {", ".join([*MONTOS.values(), *RAZONES.values()])}
                                    FROM indicador WHERE fecha >= '{DESDE}'""").fetchall():
        d, i = bancos[banco], lugar[f]
        for c, x in zip((*MONTOS, *RAZONES), v):
            d[c][i] = corto(x) if c in MONTOS else x if x is None else round(x, 5)
        for s in SEGMENTOS:
            d["b"][s][i] = d["i"][s][i] = d["t"][s][i] = 0
    for banco, f, s, b, m, t in con.sql(f"""SELECT banco, fecha, segmento, bruta, improductiva, coalesce(temprana, 0)
                                            FROM cartera_segmento LEFT JOIN mora_temprana USING (banco, fecha, segmento)
                                            WHERE fecha >= '{DESDE}'""").fetchall():
        if s in SEGMENTOS:
            for c, x in zip("bit", (b, m, t)):
                bancos[banco][c][s][lugar[f]] = corto(x)
        elif b:
            raise ValueError(f"{banco} tiene cartera de {s} en {f} y el tablero no la muestra")
    return {"fechas": [f.isoformat() for f in fechas], "bancos": bancos}


def main() -> None:
    con = base()
    pruebas = con.sql("FROM validacion").fetchall()
    for nombre, casos, malos in pruebas:
        print(f"{'ok ' if not malos else 'MAL'} {nombre}: {casos:,} casos, {malos} diferencias")
    if any(malos for *_, malos in pruebas):
        sys.exit("La validación encontró diferencias: no se genera el tablero.")
    datos = exportar(con)
    datos["validacion"] = [list(p) for p in pruebas]
    lugar = {f: i for i, f in enumerate(datos["fechas"])}
    datos["alertas"] = [[lugar[f.isoformat()], b, i, round(c, 5), round(h, 5), round(d, 5)] for f, b, i, c, h, d in con.sql(
        f"SELECT fecha, banco, indicador, cambio, habitual, dispersion FROM alerta WHERE fecha >= '{DESDE}' AND banco <> 'Sistema' ORDER BY fecha DESC, abs(distancia) DESC").fetchall()]
    (RAIZ / "demo/datos.json").write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")))
    con.sql(f"SELECT * FROM indicador ORDER BY fecha, banco").df().to_csv(RAIZ / "resultados/indicadores.csv", index=False, float_format="%.6f")
    print(f"demo/datos.json: {(RAIZ / 'demo/datos.json').stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
