-- Cartera por segmento: la improductiva suma lo que no devenga intereses y lo vencido.
CREATE OR REPLACE VIEW cartera_segmento AS
SELECT s.banco, s.fecha, c.segmento,
       sum(s.saldo)                                              AS bruta,
       coalesce(sum(s.saldo) FILTER (c.estado = 'improductiva'), 0) AS improductiva
FROM saldo s
JOIN cuenta c USING (cuenta)
GROUP BY ALL;

-- Mora temprana: cuotas con 90 días de atraso o menos. La cartera covid (1493 y 1496) no trae días de atraso y no entra.
CREATE OR REPLACE VIEW mora_temprana AS
SELECT s.banco, s.fecha, c.segmento, sum(s.saldo) AS temprana
FROM saldo s
JOIN tramo t ON t.cuenta = s.cuenta AND t.hasta <= 90
JOIN cuenta c ON c.cuenta = t.cuenta_vencida
GROUP BY ALL;

-- Una fila por banco y mes, solo cuando el banco reporta activos.
CREATE OR REPLACE VIEW balance_mes AS
SELECT banco, fecha,
       sum(saldo) FILTER (cuenta = '1')                               AS activo,
       coalesce(sum(saldo) FILTER (cuenta = '3'), 0)                  AS patrimonio,
       coalesce(sum(saldo) FILTER (cuenta = '11'), 0)                 AS fondos_disponibles,
       coalesce(sum(saldo) FILTER (cuenta IN ('2101', '2102', '210305', '210310')), 0) AS depositos_corto_plazo,
       coalesce(sum(saldo) FILTER (cuenta = '21'), 0)                 AS depositos,
       coalesce(sum(saldo) FILTER (cuenta = '2101'), 0)               AS depositos_vista,
       coalesce(sum(saldo) FILTER (cuenta = '2103'), 0)               AS depositos_plazo,
       coalesce(-sum(saldo) FILTER (cuenta = '1499'), 0)              AS provisiones
FROM saldo
GROUP BY ALL
HAVING activo > 0;

-- Resultados acumulados desde enero. Las cuentas 5x son ingresos y las 4x, gastos.
CREATE OR REPLACE VIEW resultado_mes AS
SELECT banco, fecha,
       sum(CASE WHEN cuenta LIKE '5%' THEN saldo ELSE -saldo END)     AS ganancia,
       coalesce(sum(CASE WHEN cuenta LIKE '5%' THEN saldo ELSE -saldo END)
                FILTER (cuenta IN ('51', '52', '53', '54', '41', '42', '43', '44')), 0) AS margen_neto,
       coalesce(sum(saldo) FILTER (cuenta = '45'), 0)                 AS gasto_operacion
FROM saldo
WHERE length(cuenta) = 2 AND (cuenta LIKE '4%' OR cuenta LIKE '5%')
GROUP BY ALL;

-- Activo y patrimonio promedio: de diciembre del año anterior al mes que se mide.
CREATE OR REPLACE VIEW promedio_anual AS
SELECT h.banco, h.fecha, avg(m.activo) AS activo, avg(m.patrimonio) AS patrimonio
FROM balance_mes h
JOIN balance_mes m ON m.banco = h.banco
                  AND m.fecha BETWEEN make_date(year(h.fecha) - 1, 12, 31) AND h.fecha
GROUP BY ALL;

CREATE OR REPLACE VIEW indicador AS
WITH cartera AS (
    SELECT banco, fecha, sum(bruta) AS bruta, sum(improductiva) AS improductiva
    FROM cartera_segmento
    GROUP BY ALL
),
temprana AS (
    SELECT banco, fecha, sum(temprana) AS temprana FROM mora_temprana GROUP BY ALL
)
SELECT b.banco, b.fecha, b.activo, b.patrimonio, b.depositos, b.depositos_vista, b.depositos_plazo,
       coalesce(c.bruta, 0)                                  AS cartera_bruta,
       coalesce(c.improductiva, 0)                           AS cartera_improductiva,
       b.provisiones,
       c.improductiva / nullif(c.bruta, 0)                   AS morosidad,
       coalesce(t.temprana, 0) / nullif(c.bruta, 0)          AS mora_temprana,
       b.provisiones / nullif(c.improductiva, 0)             AS cobertura,
       b.fondos_disponibles, b.depositos_corto_plazo,
       b.fondos_disponibles / nullif(b.depositos_corto_plazo, 0) AS liquidez,
       b.depositos_vista / nullif(b.depositos, 0)            AS parte_vista,
       r.ganancia, r.gasto_operacion, r.margen_neto,
       r.ganancia * 12 / month(b.fecha) / nullif(p.activo, 0)     AS roa,
       r.ganancia * 12 / month(b.fecha) / nullif(p.patrimonio, 0) AS roe,
       r.gasto_operacion / nullif(r.margen_neto, 0)          AS gasto_margen,
       nullif(o.valor, 0)                                    AS solvencia
FROM balance_mes b
LEFT JOIN cartera c USING (banco, fecha)
LEFT JOIN temprana t USING (banco, fecha)
LEFT JOIN resultado_mes r USING (banco, fecha)
LEFT JOIN promedio_anual p USING (banco, fecha)
LEFT JOIN oficial o ON o.banco = b.banco AND o.fecha = b.fecha AND o.indicador = 'solvencia';
