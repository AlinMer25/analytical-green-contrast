"""Qué ventas se cuentan (decisión del 30/12/2026): solo dejan afuera a una
venta los datos que cambian el resultado."""

import pytest
from docx import Document

from src import config as cfg
from src import report
from src import sections as sc
from src import metrics as m
from src import validate as v


@pytest.mark.parametrize("columna", [
    cfg.CLIENTE_ID, cfg.CLIENTE_NOMBRE, cfg.ID_ORDEN, cfg.CATEGORIA,
    cfg.SUBCATEGORIA, cfg.PROVEEDOR, cfg.SKU, cfg.PLATAFORMA, cfg.CANAL])
def test_dato_que_no_es_contable_no_deja_afuera(venta_blanca, columna):
    df = venta_blanca.copy()
    df[columna] = None
    assert v.completas(df).all()


@pytest.mark.parametrize("columna,valor", [
    (cfg.FECHA, None), (cfg.REGIMEN, None), (cfg.REGIMEN, "otro"),
    (cfg.MONTO, None), (cfg.MONTO, 0.0), (cfg.MONTO_SIN_IVA, None),
    (cfg.COSTO_UNITARIO, None), (cfg.COSTO_UNITARIO, 0.0), (cfg.COSTO_TOTAL, 0.0),
    (cfg.CALCULO_IVA, float("nan")), (cfg.CALCULO_IVA, 1.0),
    (cfg.COMISION_PCT, None), (cfg.DIFERENCIA_ENVIO, None), (cfg.GANANCIA_NETA, None)])
def test_dato_contable_deja_afuera_y_dice_cual(venta_blanca, columna, valor):
    df = venta_blanca.copy()
     # NaN y no None: así llega un vacío de verdad desde la planilla (columna
     # numérica). Con None la columna pasa a texto y comparar da un aviso.
    df[columna] = float("nan") if valor is None else valor
    assert not v.completas(df).any()
    assert v.datos_faltantes(df).iloc[0] != ""
    assert "R19" in [h.id for h in v.validar(df)]


def test_cero_valido_no_deja_afuera(venta_blanca):
    """Envío gratis (diferencia 0) y ventas en Negro (IIBB 0) son normales."""
    df = venta_blanca.copy()
    df[cfg.DIFERENCIA_ENVIO] = 0.0
    df[cfg.IIBB] = 0.0
    assert v.completas(df).all()


def test_el_informe_excluye_avisa_y_no_infla_la_ganancia(sinteticos, tmp_path):
    df = sinteticos.copy()
    sept = sc.filtrar_periodo(df, "2026-09").index
    df[cfg.CLIENTE_ID] = None                         # esto no tiene que excluir
    df.loc[sept[0], [cfg.COSTO_UNITARIO, cfg.COSTO_TOTAL, cfg.COSTO_SIN_IVA]] = 0.0
    planilla = tmp_path / "p.xlsx"
    df.to_excel(planilla, sheet_name=cfg.HOJA_VENTAS, index=False)
    ruta = report.generar(planilla, "2026-09", salida=tmp_path / "i.docx")
    doc = Document(str(ruta))
    texto = "\n".join(p.text for p in doc.paragraphs)
    assert f"Análisis sobre {len(sept) - 1} operaciones" in texto
    assert "No se cuentan 1 venta(s)" in texto
    anexo = "\n".join(c.text for t in doc.tables[-1:] for r in t.rows for c in r.cells)
    assert "no se cuenta, falta: Costo Unitario" in anexo


def test_informe_y_preliminar_cuentan_lo_mismo(sinteticos):
    """Invariante P3, ahora también con filas incompletas."""
    from src import preliminar as pr
    df = sinteticos.copy()
    sept = sc.filtrar_periodo(df, "2026-09").index
    df.loc[sept[:3], cfg.COSTO_UNITARIO] = 0.0
    p = pr.analizar(df, "2026-09", hasta=30)
    r = m.resumen(m.calcular(sc.filtrar_periodo(df[v.completas(df)], "2026-09")))
    assert p.ventas_analizadas == r["operaciones"] == len(sept) - 3
    assert p.monto_excluido == pytest.approx(df.loc[sept[:3], cfg.MONTO].sum())
