-- Alertas: meses en que un banco se sale de su propio comportamiento, no del de los demás.
-- Se compara el cambio del mes con los 36 cambios anteriores del mismo banco. Mediana y MAD
-- (desviación absoluta mediana) en lugar de promedio y desviación: un salto viejo no esconde a uno nuevo.
CREATE OR REPLACE VIEW cambio_mensual AS
WITH valores AS (
    UNPIVOT (SELECT banco, fecha, ln(nullif(cartera_bruta, 0)) AS cartera, ln(nullif(depositos, 0)) AS depositos,
                    morosidad, liquidez
             FROM indicador)
    ON cartera, depositos, morosidad, liquidez INTO NAME indicador VALUE valor
),
cambios AS (
    SELECT banco, fecha, indicador,
           valor - lag(valor) OVER (PARTITION BY banco, indicador ORDER BY fecha) AS diferencia
    FROM valores
)
-- Cartera y depósitos cambian en porcentaje; morosidad y liquidez, en puntos.
SELECT banco, fecha, indicador,
       CASE WHEN indicador IN ('cartera', 'depositos') THEN exp(diferencia) - 1 ELSE diferencia END AS cambio
FROM cambios WHERE diferencia IS NOT NULL;

CREATE OR REPLACE VIEW alerta AS
WITH historia AS (
    SELECT *, median(cambio) OVER previos AS habitual,
           1.4826 * mad(cambio) OVER previos AS dispersion,
           count(*) OVER previos AS meses
    FROM cambio_mensual
    WINDOW previos AS (PARTITION BY banco, indicador ORDER BY fecha ROWS BETWEEN 36 PRECEDING AND 1 PRECEDING)
)
SELECT banco, fecha, indicador, cambio, habitual, dispersion,
       (cambio - habitual) / nullif(dispersion, 0) AS distancia
FROM historia
WHERE meses = 36
  AND abs(cambio - habitual) > 4 * dispersion
  -- Un cambio raro pero minúsculo no es una alerta.
  AND abs(cambio) >= CASE indicador WHEN 'morosidad' THEN 0.0025 WHEN 'liquidez' THEN 0.05 ELSE 0.05 END;
