-- Cada fila compara lo calculado aquí con lo que publica la Superintendencia.
CREATE OR REPLACE TABLE validacion AS
WITH calculado AS (
    UNPIVOT (SELECT banco, fecha, morosidad, cobertura, liquidez, roe, roa, gasto_margen FROM indicador)
    ON morosidad, cobertura, liquidez, roe, roa, gasto_margen INTO NAME indicador VALUE valor
    UNION ALL
    SELECT banco, fecha, 'morosidad_' || segmento, improductiva / nullif(bruta, 0)
    FROM cartera_segmento
    WHERE segmento IN ('productivo', 'consumo', 'vivienda', 'microcredito')
),
pares AS (
    SELECT o.indicador, o.banco, o.fecha, c.valor AS calculado, o.valor AS publicado,
           abs(c.valor - o.valor) AS diferencia
    FROM oficial o
    JOIN balance_mes b USING (banco, fecha)
    LEFT JOIN calculado c USING (banco, fecha, indicador)
    WHERE o.indicador <> 'solvencia'   -- no se calcula: se toma tal como se publica
)
SELECT 'indicador publicado: ' || indicador AS prueba, count(*) AS casos,
       -- La fuente escribe 0 cuando la división no existe; aquí queda vacío.
       count(*) FILTER (diferencia > 0.00005 * greatest(1, abs(publicado)) OR (calculado IS NULL AND publicado <> 0)) AS diferencias
FROM pares GROUP BY indicador
UNION ALL
SELECT 'cartera por segmento = cuenta 14 + provisiones', count(*),
       count(*) FILTER (abs(i.cartera_bruta - (s.saldo + i.provisiones)) > 1)
FROM indicador i JOIN saldo s ON s.banco = i.banco AND s.fecha = i.fecha AND s.cuenta = '14'
UNION ALL
SELECT 'tramos de atraso = cartera vencida', count(*), count(*) FILTER (abs(partes - coalesce(total, 0)) > 0.01)
FROM (SELECT s.banco, s.fecha, t.cuenta_vencida AS cuenta, sum(s.saldo) AS partes
      FROM saldo s JOIN tramo t USING (cuenta) GROUP BY ALL)
LEFT JOIN (SELECT banco, fecha, cuenta, saldo AS total FROM saldo) USING (banco, fecha, cuenta)
UNION ALL
SELECT 'serie = boletín mensual, cuenta por cuenta', count(*),
       count(*) FILTER (abs(coalesce(s.saldo, 0) - t.saldo) > 0.01)
FROM boletin t LEFT JOIN saldo s USING (banco, cuenta, fecha)
UNION ALL
SELECT 'suma de los 23 bancos = sistema, último mes', count(*), count(*) FILTER (abs(suma - total) > 1)
FROM (SELECT cuenta, coalesce(sum(saldo) FILTER (banco <> 'Sistema'), 0) AS suma,
             coalesce(sum(saldo) FILTER (banco = 'Sistema'), 0) AS total
      FROM saldo WHERE fecha = (SELECT max(fecha) FROM saldo) GROUP BY cuenta)
ORDER BY prueba;
