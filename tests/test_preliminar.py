"""Tests del análisis preliminar del mes (F6)."""

import pandas as pd
import pytest

from src import config as cfg
from src import metrics as m
from src import preliminar as pr
from src import sample_data as sd
from src.sections import filtrar_periodo


@pytest.fixture(scope="module")
def sinteticos():
    return sd.generar()


# ── Universo y fecha de corte ───────────────────────────────────────────

def test_por_defecto_toma_el_ultimo_mes_y_su_ultimo_dia(sinteticos):
    p = pr.analizar(sinteticos)
    ultimo = pd.to_datetime(sinteticos[cfg.FECHA], format="%d/%m/%Y").max()
    assert p.periodo == ultimo.strftime("%Y-%m")
    assert p.dia_corte == ultimo.day


def test_hasta_fuerza_el_dia_de_corte(sinteticos):
    p = pr.analizar(sinteticos, "2026-09", hasta=14)
    assert p.dia_corte == 14
    assert p.avance == pytest.approx(14 / 30 * 100)


def test_hasta_fuera_del_mes_se_rechaza(sinteticos):
    with pytest.raises(ValueError, match="entre 1 y 30"):
        pr.analizar(sinteticos, "2026-09", hasta=31)


def test_venta_incompleta_queda_afuera_de_las_metricas(sinteticos):
    """Decisión del 13/11: solo cuentan las ventas con todos los números."""
    df = sinteticos.copy()
    sept = df.index[df[cfg.FECHA].astype(str).str.startswith("02/09/2026")]
    df.loc[sept[0], cfg.COSTO_TOTAL] = None
    completo = pr.analizar(sinteticos, "2026-09", hasta=14)
    con_hueco = pr.analizar(df, "2026-09", hasta=14)
    assert con_hueco.ventas_analizadas == completo.ventas_analizadas - 1
    assert con_hueco.ventas_excluidas == 1


def test_el_numero_de_cliente_vacio_no_excluye(sinteticos):
    df = sinteticos.copy()
    if cfg.CLIENTE_ID not in df.columns:
        df[cfg.CLIENTE_ID] = None
    df[cfg.CLIENTE_ID] = None
    assert pr.completas(df).all()


# ── B2 · A igual día ────────────────────────────────────────────────────

def test_compara_el_mismo_tramo_del_mes_anterior(sinteticos):
    p = pr.analizar(sinteticos, "2026-09", hasta=10)
    agosto_1_al_10 = pr.tramo(sinteticos, "2026-08", 10)
    ventas = p.igual_dia.set_index("metrica").loc["Ventas"]
    assert ventas["anterior"] == len(agosto_1_al_10)


def test_mes_cerrado_da_lo_mismo_que_el_informe(sinteticos):
    """Invariante P3: con el mes completo, el preliminar y el informe
    tienen que dar exactamente el mismo margen y la misma facturación."""
    p = pr.analizar(sinteticos, "2026-09", hasta=30)
    informe = m.resumen(filtrar_periodo(sinteticos, "2026-09"))
    actual = p.igual_dia.set_index("metrica")["actual"]
    assert actual["Facturación"] == pytest.approx(informe["facturacion"])
    assert actual["Margen neto"] == pytest.approx(informe["margen_neto"])


# ── B3 · Proyección ─────────────────────────────────────────────────────

def test_proyeccion_lineal(sinteticos):
    p = pr.analizar(sinteticos, "2026-09", hasta=15)
    f = p.proyeccion.set_index("metrica").loc["Facturación"]
    assert f["proyeccion"] == pytest.approx(f["acumulado"] / 15 * 30)


def test_superar_pide_mas_ritmo_que_igualar(sinteticos):
    p = pr.analizar(sinteticos, "2026-09", hasta=10)
    f = p.proyeccion.set_index("metrica").loc["Facturación"]
    faltante = f["mes_anterior"] * (1 + cfg.META_SUPERAR_PCT / 100) - f["acumulado"]
    assert f["ritmo_superar"] == pytest.approx(faltante / 20)
    assert f["ritmo_superar"] > f["ritmo_igualar"]


def test_con_el_mes_terminado_no_hay_ritmo_que_pedir(sinteticos):
    p = pr.analizar(sinteticos, "2026-09", hasta=30)
    assert p.proyeccion["ritmo_igualar"].isna().all()


# ── B4 · Qué acelera y qué frena ────────────────────────────────────────

def test_aportes_de_una_dimension_suman_la_diferencia_relevante(sinteticos):
    p = pr.analizar(sinteticos, "2026-09", hasta=14)
    plat = p.movimientos[p.movimientos["dimension"] == "Plataforma"]
    esperado = (plat["fact_actual"] - plat["fact_anterior"]).sum()
    assert plat["aporte"].sum() == pytest.approx(esperado)
    assert list(p.movimientos["aporte"]) == sorted(p.movimientos["aporte"], reverse=True)


# ── Advertencia del último día ──────────────────────────────────────────

def test_ultimo_dia_a_medio_cargar_se_avisa(sinteticos):
    sept = filtrar_periodo(sinteticos, "2026-09")
    dias = pd.to_datetime(sept[cfg.FECHA], format="%d/%m/%Y").dt.day
    # Hasta el día 15, y del 15 solo una venta: claramente incompleto.
    recorte = pd.concat([sept[dias < 15], sept[dias == 15].head(1)])
    aviso = pr.advertir_ultimo_dia(recorte, 15)
    assert aviso is not None and "--hasta 14" in aviso


def test_ultimo_dia_normal_no_se_avisa(sinteticos):
    sept = filtrar_periodo(sinteticos, "2026-09")
    dias = pd.to_datetime(sept[cfg.FECHA], format="%d/%m/%Y").dt.day
    assert pr.advertir_ultimo_dia(sept[dias <= 15], 15) is None


# ── B5 · Limpieza ───────────────────────────────────────────────────────

def test_la_limpieza_incluye_las_filas_incompletas(sinteticos):
    """Las ventas que quedan afuera de las métricas son justamente las que
    hay que reparar: tienen que aparecer en el anexo."""
    df = sinteticos.copy()
    sept = df.index[df[cfg.FECHA].astype(str).str.startswith("03/09/2026")]
    df.loc[sept[0], cfg.COSTO_UNITARIO] = 0.0       # R17
    p = pr.analizar(df, "2026-09", hasta=14)
    assert "R17" in [h.id for h in p.hallazgos]
    assert any("R17" in x for x in p.revisar["Qué revisar"])


def test_el_anexo_no_invierte_dia_y_mes(sinteticos):
    """Bug encontrado al armar F6: el anexo leía '03/09/2026' como 9 de marzo."""
    df = sinteticos.copy()
    fila = df.index[df[cfg.FECHA].astype(str) == "03/09/2026"][0]
    df.loc[fila, cfg.COSTO_UNITARIO] = 0.0
    p = pr.analizar(df, "2026-09", hasta=14)
    assert "03/09/2026" in list(p.revisar["Fecha"])
