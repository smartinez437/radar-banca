-- Posición de cada banco dentro del mes y cambio frente a un año antes.
CREATE OR REPLACE VIEW posicion AS
SELECT banco, fecha, cartera_bruta, morosidad, cobertura, liquidez,
       cartera_bruta / sum(cartera_bruta) OVER mes               AS participacion,
       rank() OVER (mes ORDER BY cartera_bruta DESC)             AS puesto_cartera,
       cartera_bruta / nullif(lag(cartera_bruta, 12) OVER hist, 0) - 1 AS crecimiento_anual,
       morosidad - lag(morosidad, 12) OVER hist                  AS cambio_morosidad,
       liquidez - lag(liquidez, 12) OVER hist                    AS cambio_liquidez
FROM indicador
WHERE banco <> 'Sistema'
WINDOW mes AS (PARTITION BY fecha), hist AS (PARTITION BY banco ORDER BY fecha);

-- Concentración: índice Herfindahl-Hirschman y peso de los cuatro bancos con más cartera.
CREATE OR REPLACE VIEW concentracion AS
SELECT fecha,
       sum((participacion * 100) ^ 2)                    AS hhi,
       sum(participacion) FILTER (puesto_cartera <= 4)   AS cuatro_mayores
FROM posicion GROUP BY fecha;

-- ¿Por qué cambió la morosidad en 12 meses? La morosidad total es un promedio ponderado:
--   efecto mora: el segmento se paga mejor o peor.
--   efecto mezcla: la cartera se mueve hacia segmentos con más o menos mora.
-- Los dos efectos, sumados por segmento, dan exactamente el cambio total.
CREATE OR REPLACE VIEW causa_morosidad AS
WITH partes AS (
    SELECT banco, fecha, segmento,
           bruta / nullif(sum(bruta) OVER (PARTITION BY banco, fecha), 0)      AS peso,
           coalesce(improductiva / nullif(bruta, 0), 0)                        AS mora,
           sum(improductiva) OVER (PARTITION BY banco, fecha)
             / nullif(sum(bruta) OVER (PARTITION BY banco, fecha), 0)          AS mora_total
    FROM cartera_segmento
),
pares AS (
    SELECT coalesce(h.banco, a.banco) AS banco,
           coalesce(h.fecha, last_day(a.fecha + INTERVAL 12 MONTH)) AS fecha,
           coalesce(h.segmento, a.segmento) AS segmento,
           coalesce(h.peso, 0) AS peso1, coalesce(a.peso, 0) AS peso0,
           -- Si un segmento aparece o desaparece, todo su aporte es efecto mezcla.
           coalesce(h.mora, a.mora) AS mora1, coalesce(a.mora, h.mora) AS mora0
    FROM partes h
    FULL JOIN partes a
      ON a.banco = h.banco AND a.segmento = h.segmento AND a.fecha = last_day(h.fecha - INTERVAL 12 MONTH)
)
SELECT p.banco, p.fecha, p.segmento,
       (p.peso1 + p.peso0) / 2 * (p.mora1 - p.mora0)                                   AS efecto_mora,
       ((p.mora1 + p.mora0) / 2 - (i.morosidad + j.morosidad) / 2) * (p.peso1 - p.peso0) AS efecto_mezcla
FROM pares p
JOIN indicador i ON i.banco = p.banco AND i.fecha = p.fecha
JOIN indicador j ON j.banco = p.banco AND j.fecha = last_day(p.fecha - INTERVAL 12 MONTH);
