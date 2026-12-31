"""Reescribe en README.md y datos/LEEME.md las partes que dependen del mes."""
import re
from pathlib import Path

from radar.construir import base

RAIZ = Path(__file__).resolve().parents[1]
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


def nombre(f) -> str:
    return f"{MESES[f.month - 1]} de {f.year}"


def num(v, d=1, signo=False) -> str:
    if signo and round(v, d) == 0:
        v = 0.0
    t = f"{v:{'+' if signo and v else ''},.{d}f}"
    return t.translate(str.maketrans(",.-", ".,−"))


def resumen(con) -> str:
    filas = {f: dict(zip(c, v)) for c in [con.sql("FROM indicador LIMIT 0").columns]
             for v in con.sql("FROM indicador WHERE banco = 'Sistema'").fetchall() for f in [v[c.index("fecha")]]}
    hoy = max(filas)
    antes = lambda f: next(g for g in filas if (g.year, g.month) == (f.year - 1, f.month))
    a, b = filas[hoy], filas[antes(hoy)]
    s = max(f for f in filas if filas[f]["solvencia"] is not None)
    monto = lambda t, c: f"| {t} | {num(a[c] / 1000, 0)} millones de dólares | {num((a[c] / b[c] - 1) * 100, 1, True)} % |"

    def razon(t, c, d=1, f=hoy):
        x, y = filas[f][c] * 100, filas[antes(f)][c] * 100
        return f"| {t} | {num(x, 0 if x > 100 else d)} % | {num(x - y, d, True)} puntos |"

    mora, mezcla = [v * 100 for v in con.execute(
        "SELECT sum(efecto_mora), sum(efecto_mezcla) FROM causa_morosidad WHERE banco = 'Sistema' AND fecha = ?", [hoy]).fetchone()]
    return "\n".join([
        f"## Qué se ve en {nombre(hoy)}", "",
        "| Sistema de bancos privados | Valor | En 12 meses |", "|---|---|---|",
        monto("Cartera bruta", "cartera_bruta"), monto("Depósitos del público", "depositos"),
        razon("Morosidad", "morosidad", 2), razon("Fondos disponibles / depósitos de corto plazo", "liquidez"),
        razon("Provisiones / cartera improductiva", "cobertura"), razon("ROE", "roe"),
        razon("Gastos de operación / margen neto financiero", "gasto_margen"),
        razon("Solvencia" if s == hoy else f"Solvencia ({MESES[s.month - 1]})", "solvencia", 1, s), "",
        f"- **Por qué cambió la morosidad.** Del cambio de {num(mora + mezcla, 2, True)} puntos en 12 meses, {num(mora, 2, True)} vienen de la mora "
        f"dentro de los segmentos y {num(mezcla, 2, True)} del peso de cada segmento en la cartera.",
    ])


def poner(ruta: Path, marca: str, texto: str) -> None:
    viejo = ruta.read_text(encoding="utf-8")
    nuevo, n = re.subn(rf"(<!-- {marca} -->).*?(<!-- /{marca} -->)", lambda m: m[1] + texto + m[2], viejo, flags=re.S)
    assert n == 1, f"{ruta.name}: falta la marca {marca}"
    ruta.write_text(nuevo, encoding="utf-8")


def main() -> None:
    con = base()
    poner(RAIZ / "README.md", "mes", "\n" + resumen(con) + "\n")
    casos = con.sql("SELECT sum(casos) FROM (FROM validacion) t(prueba, casos, malos)").fetchall()[0][0]
    poner(RAIZ / "README.md", "casos", num(casos, 0))
    poner(RAIZ / "datos/LEEME.md", "mes", nombre(con.sql("SELECT max(fecha) FROM indicador").fetchall()[0][0]))


if __name__ == "__main__":
    main()
