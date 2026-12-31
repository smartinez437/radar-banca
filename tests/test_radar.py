import json
import subprocess
from pathlib import Path
from statistics import median

import pytest

from radar.construir import base

RAIZ = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def con():
    return base()


def test_todo_coincide_con_la_fuente(con):
    filas = con.sql("FROM validacion").fetchall()
    assert len(filas) == 14
    assert all(casos > 0 and malos == 0 for _, casos, malos in filas)


def test_la_validacion_detecta_un_saldo_alterado():
    con = base()
    con.execute("""UPDATE saldo SET saldo = saldo * 1.01
                   WHERE banco = 'Loja' AND cuenta = '1426' AND fecha = (SELECT max(fecha) FROM saldo)""")
    con.execute((RAIZ / "sql/03_validacion.sql").read_text())
    malos = {p for p, _, n in con.sql("FROM validacion").fetchall() if n}
    assert "indicador publicado: morosidad_consumo" in malos
    assert "serie = boletín mensual, cuenta por cuenta" in malos


def test_un_saldo_por_banco_cuenta_y_mes(con):
    assert con.sql("SELECT count(*) FROM (FROM saldo SELECT banco, cuenta, fecha GROUP BY ALL HAVING count(*) > 1)").fetchall() == [(0,)]


def test_no_faltan_meses(con):
    huecos = con.sql("""SELECT banco FROM indicador GROUP BY banco
                        HAVING count(*) <> date_diff('month', min(fecha), max(fecha)) + 1""").fetchall()
    assert huecos == []


def test_los_efectos_suman_el_cambio(con):
    [(n, error)] = con.sql("""
        SELECT count(*), max(abs(c.total - (i.morosidad - j.morosidad)))
        FROM (SELECT banco, fecha, sum(efecto_mora + efecto_mezcla) AS total FROM causa_morosidad GROUP BY ALL) c
        JOIN indicador i USING (banco, fecha)
        JOIN indicador j ON j.banco = c.banco AND j.fecha = last_day(c.fecha - INTERVAL 12 MONTH)
        WHERE i.morosidad IS NOT NULL AND j.morosidad IS NOT NULL""").fetchall()
    assert n > 5000 and error < 1e-9


def test_la_alerta_mira_solo_el_pasado_del_banco(con):
    [(b, f, i, cambio, habitual, dispersion)] = con.sql("""SELECT banco, fecha, indicador, cambio, habitual, dispersion
        FROM alerta WHERE banco <> 'Sistema' ORDER BY fecha DESC, distancia DESC LIMIT 1""").fetchall()
    antes = [c for (c,) in con.execute("""SELECT cambio FROM cambio_mensual WHERE banco = ? AND indicador = ? AND fecha < ?
                                           ORDER BY fecha DESC LIMIT 36""", [b, i, f]).fetchall()]
    centro = median(antes)
    assert len(antes) == 36 and habitual == pytest.approx(centro)
    assert dispersion == pytest.approx(1.4826 * median(abs(c - centro) for c in antes))
    assert abs(cambio - habitual) > 4 * dispersion


def test_el_puesto_uno_es_el_valor_mas_alto(con):
    codigo = """const c = require('./demo/calculo.js'), d = require('./demo/datos.json'), t = d.fechas.length - 1;
      console.log(JSON.stringify(Object.keys(d.bancos).map((b) => [b, c.puesto(d.bancos, b, 'roe', t)?.[0] ?? null])));"""
    js = dict(json.loads(subprocess.run(["node", "-e", codigo], cwd=RAIZ, capture_output=True, text=True, check=True).stdout))
    sql = dict(con.sql("""SELECT banco, rank() OVER (ORDER BY roe DESC) FROM indicador
                          WHERE banco <> 'Sistema' AND fecha = (SELECT max(fecha) FROM indicador)""").fetchall())
    assert js.pop("Sistema") is None and js == sql


def test_el_tablero_calcula_lo_mismo_que_sql(con):
    datos = json.loads((RAIZ / "demo/datos.json").read_text())
    codigo = """
      const c = require('./demo/calculo.js'), d = require('./demo/datos.json'), o = [];
      for (const [b, x] of Object.entries(d.bancos)) for (let t = 0; t < d.fechas.length; t++) {
        const r = t >= 12 && c.causas(x, t);
        o.push([b, d.fechas[t], ...['cartera', 'morosidad', 'liquidez', 'cobertura', 'temprana', 'depositos', 'vista', 'roe', 'roa', 'gasto', 'solvencia'].map((i) => c.valor(x, i, 'total', t)),
                r ? r.find((s) => s.segmento === 'consumo').mora : null, r ? r.find((s) => s.segmento === 'consumo').mezcla : null]);
      }
      console.log(JSON.stringify(o));"""
    js = json.loads(subprocess.run(["node", "-e", codigo], cwd=RAIZ, capture_output=True, text=True, check=True).stdout)
    sql = {(b, f.isoformat()): r for b, f, *r in con.sql("""
        SELECT i.banco, i.fecha, cartera_bruta, morosidad, liquidez, cobertura, mora_temprana, depositos, parte_vista, roe, roa,
               gasto_margen, solvencia, efecto_mora, efecto_mezcla
        FROM indicador i LEFT JOIN causa_morosidad c ON c.banco = i.banco AND c.fecha = i.fecha AND c.segmento = 'consumo'""").fetchall()}
    comparados = 0
    for b, f, *v in js:
        for k, (a, z) in enumerate(zip(v, sql.get((b, f), [None] * 13))):
            if a is None:  # el tablero oculta las divisiones que no informan y los meses sin banco
                continue
            assert a == pytest.approx(z or 0, rel=1e-3, abs=5e-5 if k else 1), (b, f, k)
            comparados += 1
    assert len(js) == len(datos["fechas"]) * 24 and comparados > 35000


def test_los_textos_del_mes_estan_al_dia(con):
    from radar.resumen import nombre, resumen
    assert resumen(con) in (RAIZ / "README.md").read_text(encoding="utf-8")
    [(ultimo,)] = con.sql("SELECT max(fecha) FROM indicador").fetchall()
    assert nombre(ultimo) in (RAIZ / "datos/LEEME.md").read_text(encoding="utf-8")
    assert f"financiero mensual, a {nombre(ultimo)}." in (RAIZ / "demo/index.html").read_text(encoding="utf-8")
