"""
semanas.py — Las semanas del mes: un solo criterio para todo el motor.

Se cuentan cada siete días DESDE EL DÍA 1, no de lunes a lunes. La cuarta va
del 22 a fin de mes (28, 29, 30 o 31), así que tiene entre 7 y 10 días.

Las usan el informe (gráfico semanal y mod.evolucion) y las proyecciones
(curva semanal y backtest). Viven acá para que ninguno las defina por su
cuenta: lo que se ve en el gráfico es exactamente lo que aprende el motor.
"""

from __future__ import annotations

import pandas as pd

from . import config as cfg
from . import metrics as m
from .ingest import a_fecha
from .sections import filtrar_periodo

CORTES_SEMANA = [(1, 7), (8, 14), (15, 21), (22, 31)]


def limites(dias_mes: int) -> list[tuple[int, int]]:
    """Primer y último día de cada semana, según el largo del mes."""
    return [(desde, min(hasta, dias_mes)) for desde, hasta in CORTES_SEMANA]


def semanas(df: pd.DataFrame, periodo: str) -> pd.DataFrame:
    """Resumen por semana del mes, con facturación diaria promedio."""
    actual = filtrar_periodo(df, periodo)
    if m.C_GANANCIA_NETA not in actual.columns:
        actual = m.calcular(actual)
    dia = a_fecha(actual[cfg.FECHA]).dt.day
    dias_del_mes = pd.Period(periodo, freq="M").days_in_month

    filas = []
    for n, (desde, hasta) in enumerate(limites(dias_del_mes), start=1):
        tramo = actual[(dia >= desde) & (dia <= hasta)]
        dias = hasta - desde + 1
        base = float(tramo[m.C_BASE].sum())
        neta = float(tramo[m.C_GANANCIA_NETA].sum())
        filas.append({
            "semana": f"S{n} ({desde}-{hasta})",
            "dias": dias,
            "operaciones": len(tramo),
            "facturacion": base,
            "facturacion_diaria": base / dias,
            "ganancia_neta": neta,
            "margen_neto": neta / base * 100 if base else 0.0,
        })
    return pd.DataFrame(filas)
