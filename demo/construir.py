"""Une datos, SQL, fórmulas y fuentes en demo/index.html, un solo archivo que funciona sin servidor."""
import base64
import json
from datetime import date
from pathlib import Path

D = Path(__file__).resolve().parent
SQL = [("Indicadores", "02_indicadores"), ("Análisis", "04_analisis"), ("Alertas", "05_alertas"), ("Validación", "03_validacion"), ("Modelo", "01_modelo")]
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
ultimo = date.fromisoformat(json.loads((D / "datos.json").read_text())["fechas"][-1])
html = (D / "plantilla.html").read_text()
fuente = lambda n: base64.b64encode((D / f"fuentes/{n}-latin-wght-normal.woff2").read_bytes()).decode()
for clave, valor in {
    "/*DATOS*/": (D / "datos.json").read_text(),
    "/*MES*/": f"{MESES[ultimo.month - 1]} de {ultimo.year}",
    "/*SQL*/": json.dumps([[n, (D.parent / f"sql/{f}.sql").read_text().strip()] for n, f in SQL], ensure_ascii=False).replace("</", "<\\/"),
    "/*CALCULO*/": (D / "calculo.js").read_text(),
    "/*GEIST*/": fuente("geist"),
    "/*MONO*/": fuente("jetbrains-mono"),
}.items():
    assert html.count(clave) == 1, clave
    html = html.replace(clave, valor)
(D / "index.html").write_text(html)
print(f"demo/index.html: {len(html) / 1024:.0f} KB")
