# Datos

`saldos.parquet`, `oficiales.parquet` y `boletin.parquet` salen de los boletines públicos de la Superintendencia de Bancos del Ecuador, a <!-- mes -->noviembre de 2026<!-- /mes -->. Montos en miles de dólares. Están incluidos para que el proyecto funcione sin descargar nada.

`python -m radar.actualizar` busca un mes nuevo y hace todo. Para hacerlo a mano, descarga a `datos/crudos/`, sin descomprimir:

- [Series mensuales de bancos privados](https://www.superbancos.gob.ec/estadisticas/portalestudios/bancos-2/), carpeta del año: el archivo "Total Series Bancos Privados" y los 23 de "Boletines de Series por Entidad".
- [Boletín financiero mensual](https://www.superbancos.gob.ec/estadisticas/portalestudios/bancos/) del mismo mes.

Luego ejecuta `python -m radar.extraer`. Si cambia la lista de bancos, ajusta `sql/bancos.csv` y el número esperado en `radar/extraer.py`.
