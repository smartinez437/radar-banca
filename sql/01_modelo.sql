-- Modelo: dos dimensiones y una tabla de hechos con un saldo por entidad, cuenta y mes.
CREATE OR REPLACE TABLE banco AS
SELECT entidad, banco, grupo FROM read_csv('sql/bancos.csv', header = true, all_varchar = true);

CREATE OR REPLACE TABLE cuenta AS
SELECT cuenta, segmento, estado FROM read_csv('sql/cuentas.csv', header = true, all_varchar = true);

CREATE OR REPLACE TABLE tramo AS          -- cuotas vencidas según sus días de atraso
SELECT cuenta, left(cuenta, 4) AS cuenta_vencida, desde::INT AS desde, hasta::INT AS hasta
FROM read_csv('sql/tramos.csv', header = true, all_varchar = true);

CREATE OR REPLACE TABLE saldo AS          -- miles de dólares
SELECT b.banco, s.cuenta, s.fecha, s.saldo
FROM 'datos/saldos.parquet' s
JOIN banco b USING (entidad);

CREATE OR REPLACE TABLE oficial AS
SELECT b.banco, o.indicador, o.fecha, o.valor
FROM 'datos/oficiales.parquet' o
JOIN banco b USING (entidad);

CREATE OR REPLACE TABLE boletin AS
SELECT coalesce(b.banco, CASE t.columna WHEN 'TOTAL BANCOS PRIVADOS' THEN 'Sistema' END) AS banco,
       t.cuenta, t.fecha, t.saldo
FROM 'datos/boletin.parquet' t
LEFT JOIN banco b ON b.entidad = t.columna
WHERE b.banco IS NOT NULL OR t.columna = 'TOTAL BANCOS PRIVADOS';
