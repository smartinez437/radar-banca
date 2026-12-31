from datetime import date

import pytest

from radar import descargar
from radar.descargar import completo, entradas, mes_de, siguiente


def archivo(nombre):
    return {"id": nombre, "nombre": nombre, "carpeta": False}


SERIES = [archivo("Total Series Bancos Privados DIC 2026"), *(archivo(f"Series Banco {i} DICIEMBRE 2026") for i in range(23))]
BOLETINES = [archivo("12. BOLETÍN BANCOS DICIEMBRE 2026"), archivo("11. BOLETÍN BANCOS NOVIEMBRE 2026")]


@pytest.mark.parametrize("nombre, mes", [
    ("Total Series Bancos Privados NOV 2026", (2026, 11)),
    ("Series Banco Comercial de Manabí  NOVIEMBRE 2026", (2026, 11)),
    ("5. BOLETIN BANCOS MAYO 2026", (2026, 5)),
    ("9. BOLETÍN BANCOS SEPTIEMBRE 2026", (2026, 9)),
    ("Año 2026", None),
    ("Boletines de Series por Entidad - Bancos Privados", None),
])
def test_lee_el_mes_del_nombre(nombre, mes):
    assert mes_de(nombre) == mes


def test_lista_de_archivos():
    html = """<div class="entry folder pf" data-id="0" data-name="Arriba"></div>
              <div class="entry folder" data-id="1" data-name="Año 2026"></div>
              <div class='entry file' data-id='2' data-name='Series Banco Rumi&ntilde;ahui NOVIEMBRE 2026'><a href="#"></a></div>"""
    assert [(e["id"], e["nombre"], e["carpeta"]) for e in entradas(html)] == [
        ("1", "Año 2026", True), ("2", "Series Banco Rumiñahui NOVIEMBRE 2026", False)]


def test_espera_a_que_esten_los_25_archivos():
    assert len(completo(SERIES, BOLETINES, (2026, 12))) == 25
    assert completo(SERIES[:-1], BOLETINES, (2026, 12)) is None
    assert completo(SERIES[1:], BOLETINES, (2026, 12)) is None
    assert completo(SERIES, BOLETINES[1:], (2026, 12)) is None


def test_un_banco_de_mas_detiene_todo():
    with pytest.raises(SystemExit):
        completo([*SERIES, archivo("Series Banco Nuevo DICIEMBRE 2026")], BOLETINES, (2026, 12))


class Hoy(date):
    @classmethod
    def today(cls):
        return cls(2027, 1, 20)


class Falsa:
    """El portal en enero de 2027: ya abrió la carpeta del año nuevo, vacía."""

    def __init__(self, nombre):
        self.nombre = nombre

    def lista(self, carpeta=""):
        c = lambda i, n: {"id": i, "nombre": n, "carpeta": True}
        if not carpeta:
            return [c("27", "Año 2027"), c("26", "Año 2026")]
        if carpeta == "27":
            return []
        if self.nombre == "bancos":
            return BOLETINES
        return SERIES[1:] if carpeta == "e" else [c("e", "Boletines de Series por Entidad"), SERIES[0]]


def test_encuentra_diciembre_aunque_ya_sea_otro_anio(monkeypatch):
    monkeypatch.setattr(descargar, "date", Hoy)
    monkeypatch.setattr(descargar, "Pagina", Falsa)
    mes, archivos = descargar.buscar(date(2026, 11, 30))
    assert mes == (2026, 12) and len(archivos) == 25
    assert [p.nombre for p, _ in archivos].count("bancos") == 1
    assert descargar.buscar(date(2026, 12, 31)) is None
    assert siguiente(2026, 12) == (2027, 1)


def test_si_se_corta_sigue_desde_donde_iba(monkeypatch, tmp_path):
    monkeypatch.setattr(descargar, "CRUDOS", tmp_path)
    monkeypatch.setattr(descargar, "PAUSA", 0)
    (tmp_path / "Series Banco 1 NOVIEMBRE 2026.zip").write_text("mes anterior")
    descargar.ruta(SERIES[0]).write_text("ya estaba")
    pedidos = []

    class Pagina:
        def bajar(self, a):
            pedidos.append(a["nombre"])
            descargar.ruta(a).write_text("nuevo")

    descargar.bajar([(Pagina(), a) for a in SERIES])
    assert pedidos == [a["nombre"] for a in SERIES[1:]]
    assert {p.name for p in tmp_path.iterdir()} == {f"{a['nombre']}.zip" for a in SERIES}
