"""R18: fechas mal tipeadas (caso real del 30/12/2026)."""

import pandas as pd
import pytest

from src import config as cfg
from src import preliminar as pr
from src import sample_data as sd
from src import validate as v
from src.ingest import a_fecha, cargar_ventas, detectar_fechas_malas


def revisar(fechas: list) -> list[str]:
    s = pd.Series(fechas, dtype=object)
    return detectar_fechas_malas(s, a_fecha(s)).tolist()


ENERO = [f"{d:02d}/01/2026" for d in range(1, 31)]


def test_fechas_correctas_no_se_marcan():
    assert set(revisar(ENERO)) == {""}


@pytest.mark.parametrize("mala,motivo", [
    ("1/09/20206", "no se puede leer"),
    ("31/02/2026", "no se puede leer"),
    ("25/10/0206", "año imposible"),
    ("15/01/2062", "está en el futuro"),
    ("15/01/2025", "muy lejos de las filas vecinas"),     # el año viejo, en enero
    (None, "sin fecha"),
])
def test_cada_tipo_de_error(mala, motivo):
    fechas = ENERO.copy()
    fechas[15] = mala
    r = revisar(fechas)
    assert motivo in r[15]
    assert [x for i, x in enumerate(r) if i != 15 and x] == []      # las vecinas, limpias
    if mala:
        assert mala in r[15]                                       # se ve como está escrita


def test_el_cambio_de_anio_no_es_un_error():
    diciembre = [f"{d:02d}/12/2025" for d in range(10, 32)]
    assert set(revisar(diciembre + ENERO)) == {""}


@pytest.fixture
def planilla_con_errores(tmp_path):
    df = sd.generar()
    df[cfg.FECHA] = df[cfg.FECHA].astype(object)
    df.loc[df.index[5], cfg.FECHA] = "1/09/20206"
    df.loc[df.index[-3], cfg.FECHA] = "15/01/2062"
    ruta = tmp_path / "p.xlsx"
    df.to_excel(ruta, sheet_name=cfg.HOJA_VENTAS, index=False)
    return ruta


def test_se_avisa_aunque_la_venta_no_caiga_en_el_mes(planilla_con_errores):
    p = pr.analizar(cargar_ventas(planilla_con_errores), "2026-09", hasta=14)
    r18 = [h for h in p.hallazgos if h.id == "R18"]
    assert len(r18) == 1 and r18[0].cantidad == 2 and r18[0].severidad == v.ALTA
    textos = p.revisar[p.revisar["Qué revisar"].str.contains("R18")]
    assert '1/09/20206' in textos["Qué revisar"].iloc[0]
    assert textos["Fila"].iloc[0] == "7"          # índice 5 → fila 7 de la planilla


def test_una_fecha_futura_no_se_vuelve_el_ultimo_mes(planilla_con_errores):
    assert pr.analizar(cargar_ventas(planilla_con_errores)).periodo < "2030"


def test_la_planilla_de_muestra_no_tiene_falsas_alarmas(tmp_path):
    ruta = tmp_path / "p.xlsx"
    sd.escribir(ruta)
    assert (cargar_ventas(ruta)[cfg.FECHA_MAL] == "").all()
