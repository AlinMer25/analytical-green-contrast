"""Tests de la página HTML del análisis preliminar (F6)."""

import pytest

from src import config as cfg
from src import preliminar as pr
from src import preliminar_html as ph
from src import sample_data as sd


@pytest.fixture(scope="module")
def planilla(tmp_path_factory):
    ruta = tmp_path_factory.mktemp("datos") / "ventas.xlsx"
    sd.escribir(ruta)
    return ruta


@pytest.fixture(scope="module")
def pagina(planilla, tmp_path_factory):
    salida = tmp_path_factory.mktemp("out") / "p.html"
    ruta, _ = pr.generar(planilla, "2026-09", hasta=14, salida=salida)
    return ruta.read_text(encoding="utf-8")


def test_se_genera_un_html_autocontenido(pagina):
    assert pagina.startswith("<!DOCTYPE html>")
    assert "Plotly" in pagina                       # la librería va adentro
    assert "<script src=" not in pagina             # no carga nada de internet


def test_tiene_los_cinco_bloques(pagina):
    for titulo in ("Avance del mes", "A igual día", "Proyección al cierre",
                   "Qué acelera y qué frena", "Limpieza de datos"):
        assert titulo in pagina


def test_un_panel_por_subcanal_con_el_mismo_corte(pagina):
    for clave in ("ambos", "canal_verde", "stock_verde"):
        assert f'id="panel-{clave}"' in pagina
    assert pagina.count("Día 14 de 30") == 3


def test_declara_el_supuesto_de_proyeccion(pagina):
    """Invariante P4: la proyección se presenta como estimación."""
    assert "<b>Método " in pagina and "no un resultado" in pagina


def test_el_anexo_tiene_buscador(pagina):
    assert 'id="buscar"' in pagina and 'id="anexo"' in pagina


def test_el_texto_se_escapa(planilla, tmp_path):
    """Un nombre con < y > no puede romper la página ni meter código."""
    import pandas as pd
    df = pd.read_excel(planilla, sheet_name=cfg.HOJA_VENTAS, dtype=object)
    fila = df.index[df[cfg.FECHA].astype(str) == "03/09/2026"][0]
    df.loc[fila, cfg.PRODUCTO] = "<script>alert(1)</script>"
    df.loc[fila, cfg.COSTO_UNITARIO] = 0.0                  # para que entre al anexo
    ruta = tmp_path / "v.xlsx"
    df.to_excel(ruta, sheet_name=cfg.HOJA_VENTAS, index=False)
    salida, _ = pr.generar(ruta, "2026-09", hasta=14, salida=tmp_path / "p.html")
    texto = salida.read_text(encoding="utf-8")
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in texto
    assert "<script>alert(1)</script>" not in texto


def test_subcanal_sin_ventas_no_tiene_pestana(planilla, tmp_path):
    import pandas as pd
    df = pd.read_excel(planilla, sheet_name=cfg.HOJA_VENTAS, dtype=object)
    df = df[df[cfg.CANAL] != cfg.STOCK_VERDE]
    ruta = tmp_path / "v.xlsx"
    df.to_excel(ruta, sheet_name=cfg.HOJA_VENTAS, index=False)
    salida, _ = pr.generar(ruta, "2026-09", hasta=14, salida=tmp_path / "p.html")
    texto = salida.read_text(encoding="utf-8")
    assert 'id="panel-stock_verde"' not in texto
    assert 'id="panel-canal_verde"' in texto


def test_nombre_del_archivo_lleva_mes_y_dia(planilla, tmp_path, monkeypatch):
    monkeypatch.setattr(cfg, "DIR_SALIDA", tmp_path)
    ruta, _ = pr.generar(planilla, "2026-09", hasta=7)
    assert ruta.name == "Preliminar_2026-09_d07.html"


def test_f61_grafico_semanal_y_seguimiento(planilla, tmp_path):
    """Dos cortes del mismo mes: el segundo muestra el primero."""
    salida = tmp_path / "p.html"
    for hasta in (10, 17):
        pr.generar(planilla, "2026-09", hasta=hasta, salida=salida)
    pagina = salida.read_text(encoding="utf-8")
    assert "por semana del mes" in pagina
    assert "Proyecciones anteriores de este mes" in pagina
    assert (tmp_path / "proyecciones" / "registro.csv").exists()


def test_f61_el_mes_siguiente_muestra_como_le_fue(planilla, tmp_path):
    salida = tmp_path / "p.html"
    pr.generar(planilla, "2026-08", hasta=15, salida=salida)
    pr.generar(planilla, "2026-09", hasta=10, salida=salida)
    assert "Cómo le fue a las proyecciones de" in salida.read_text(encoding="utf-8")
