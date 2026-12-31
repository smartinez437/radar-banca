# Radar de la banca ecuatoriana

Cartera, morosidad, depósitos, liquidez, rentabilidad y solvencia de los 23 bancos privados de Ecuador, mes a mes, calculadas con SQL desde las cuentas del balance y de resultados. Trae una ficha por banco y alertas estadísticas. Incluye un tablero que funciona en el navegador: abre `demo/index.html`.

![Tablero](resultados/tablero.png)

<!-- mes -->
## Qué se ve en noviembre de 2026

| Sistema de bancos privados | Valor | En 12 meses |
|---|---|---|
| Cartera bruta | 57.386 millones de dólares | +12,0 % |
| Depósitos del público | 66.010 millones de dólares | +11,2 % |
| Morosidad | 2,98 % | −0,22 puntos |
| Fondos disponibles / depósitos de corto plazo | 17,8 % | −0,3 puntos |
| Provisiones / cartera improductiva | 214 % | +4,7 puntos |
| ROE | 13,8 % | +0,9 puntos |
| Gastos de operación / margen neto financiero | 75,1 % | −2,5 puntos |
| Solvencia (octubre) | 13,3 % | −0,3 puntos |

- **Por qué cambió la morosidad.** Del cambio de −0,22 puntos en 12 meses, −0,19 vienen de la mora dentro de los segmentos y −0,03 del peso de cada segmento en la cartera.
<!-- /mes -->
- **La regla importa.** La morosidad de consumo pasó de 3,01 % a 4,55 % entre diciembre de 2022 y enero de 2023, el mes en que el paso a vencido bajó de 60 a 31 días.

## Cómo se hizo

1. **Extracción** (`radar/extraer.py`): lee 25 archivos de Excel y deja una tabla larga con entidad, cuenta, mes y saldo, desde 2003.
2. **Modelo** (`sql/01_modelo.sql`): dimensiones de banco y cuenta, y una tabla de saldos.
3. **Indicadores** (`sql/02_indicadores.sql`): cartera por segmento, morosidad, mora temprana, cobertura, liquidez, depósitos, ROE, ROA y gastos.
4. **Validación** (`sql/03_validacion.sql`): <!-- casos -->120.164<!-- /casos --> comparaciones con los indicadores publicados, el balance y otro boletín, sin diferencias. Si aparece una, el tablero no se genera.
5. **Análisis** (`sql/04_analisis.sql`): participación, crecimiento, concentración y descomposición del cambio de la morosidad en efecto mora y efecto mezcla, con funciones de ventana.
6. **Alertas** (`sql/05_alertas.sql`): compara el cambio de cada mes con los 36 anteriores del mismo banco, con mediana y desviación absoluta mediana. Avisa a más de 4 desviaciones y desde 5 % en cartera y depósitos, 5 puntos en liquidez o 0,25 puntos en morosidad.

## Reproducirlo

```sh
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m radar.construir      # corre los SQL, valida y escribe demo/datos.json
python demo/construir.py       # genera demo/index.html
python -m pytest               # necesita Node para comparar el tablero con SQL
```

## Actualización mensual

1. Una tarea de Windows (`windows/programar.ps1`) corre `python -m radar.actualizar` cada día. Si la Superintendencia ya publicó los 25 archivos de un mes nuevo, los descarga, los extrae y sube las tablas. Si no, no hace nada.
2. GitHub Actions (`.github/workflows/actualizar.yml`) valida contra la fuente, regenera el tablero y estos textos, corre las pruebas y guarda el resultado. Si algo falla, el tablero anterior se queda como está.

La descarga no corre en GitHub porque el portal no responde a sus servidores. `python -m radar.actualizar --revisar` solo dice si hay un mes nuevo.

## Límites

- La liquidez usa fondos disponibles y no incluye inversiones. No mide toda la liquidez de un banco.
- La mora temprana suma cuotas con 90 días de atraso o menos, no el crédito completo. Desde febrero de 2023 su cambio a seis meses no se relaciona con el cambio de la morosidad en los seis siguientes (correlación de 0,05), así que no sirve para anticiparla.
- El ROE y el ROA llevan a 12 meses la ganancia acumulada desde enero. En los primeros meses del año son inestables.
- La solvencia se toma tal como se publica, con un mes de retraso: el balance no trae los activos ponderados por riesgo.
- Una alerta señala un cambio poco común. No dice su causa ni que haya un problema. Los umbrales son una elección del proyecto.
- La morosidad no es comparable a ambos lados de marzo de 2020 y enero de 2023, cuando cambió el plazo para pasar a vencido.
- Desde noviembre de 2026 las cuotas diferidas por El Niño no cuentan como vencidas.
- Están los 23 bancos que operan hoy. El sistema incluye también a los que cerraron, así que la suma histórica no coincide.
- El efecto mora y el efecto mezcla describen el cambio, no explican su causa económica.

## Fuente

Superintendencia de Bancos del Ecuador, [Portal Estadístico](https://www.superbancos.gob.ec/estadisticas/portalestudios/). Proyecto personal hecho solo con datos públicos.
