"""
proyeccion.py — Proyecciones que aprenden de la historia del canal (F6.1).

Dos métodos compiten:

    lineal   el resto del mes sigue al ritmo promedio de lo que va
    semanal  el mes se reparte como se repartieron los meses anteriores
             (qué parte del total se vende en cada semana)

El BACKTEST dice cuál se equivoca menos: vuelve a cada mes cerrado, proyecta
como si no supiera el final, y compara contra lo que pasó. Con cada mes que
se cierra hay más historia, así que el perfil y la elección se actualizan
solos, sin tocar el código.

Spec: docs/05-spec-analisis-preliminar.md, sección 10
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pandas as pd

from . import config as cfg
from . import metrics as m
from .ingest import a_fecha
from .semanas import limites

METRICAS = ("facturacion", "ganancia_neta", "operaciones")
METODOS = ("lineal", "semanal")
CORTES_BACKTEST = (7, 14, 21, 28)
MIN_MESES = 2                      # invariante P8


# ──────────────────────────────────────────────────────────────────────
# La historia: totales por día de cada mes
# ──────────────────────────────────────────────────────────────────────

def diario_por_mes(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """{'2026-01': tabla con una fila por día del mes}.

    Es la única tabla que miran los métodos y el backtest: se arma una vez
    y de ahí sale todo.
    """
    d = df if m.C_GANANCIA_NETA in df.columns else m.calcular(df)
    fecha = a_fecha(d[cfg.FECHA])
    base = pd.DataFrame({
        "mes": fecha.dt.strftime("%Y-%m"), "dia": fecha.dt.day,
        "facturacion": d[m.C_BASE].astype(float),
        "ganancia_neta": d[m.C_GANANCIA_NETA].astype(float),
        "operaciones": 1.0,
    }).dropna(subset=["mes"])
    # El largo 7 deja afuera años mal tipeados: "206-10" en vez de "2026-10".
    base = base[(base["mes"].str.len() == 7) & (base["mes"] >= cfg.HISTORIA_DESDE)]

    meses = {}
    for mes, g in base.groupby("mes"):
        dias = pd.Period(str(mes), freq="M").days_in_month
        meses[str(mes)] = (g.groupby("dia")[list(METRICAS)].sum()
                           .reindex(range(1, dias + 1), fill_value=0.0))
    return meses


def por_semana(tabla: pd.DataFrame) -> pd.DataFrame:
    """De días a semanas: 4 filas (S1 a S4) y una columna por métrica."""
    return pd.DataFrame([tabla.loc[a:b].sum() for a, b in limites(len(tabla))])


def perfil(historia: dict[str, pd.DataFrame]) -> pd.DataFrame | None:
    """Qué parte del total del mes se vende en cada semana (promedio).

    Cada mes pesa lo mismo, venda mucho o poco: interesa la FORMA del mes.
    None si no hay historia suficiente (invariante P8).
    """
    partes = []
    for mes in sorted(historia)[-cfg.MESES_PERFIL_MAX:]:
        s = por_semana(historia[mes])
        if (s.sum() > 0).all():            # un mes sin ventas o en pérdida no tiene forma
            partes.append(s / s.sum())
    if len(partes) < MIN_MESES:
        return None
    return sum(partes[1:], partes[0]) / len(partes)


# ──────────────────────────────────────────────────────────────────────
# Los dos métodos: devuelven lo que FALTA vender en cada semana
# ──────────────────────────────────────────────────────────────────────

def _fraccion_pendiente(dia: int, dias_mes: int) -> list[float]:
    """Qué fracción de los días de cada semana todavía no pasó (0 a 1)."""
    return [min(max(hasta - max(dia, desde - 1), 0) / (hasta - desde + 1), 1.0)
            for desde, hasta in limites(dias_mes)]


def pendiente(metodo: str, acumulado: pd.Series, dia: int, dias_mes: int,
              forma: pd.DataFrame | None) -> pd.DataFrame:
    """Ventas proyectadas de los días que faltan, semana por semana."""
    falta = pd.Series(_fraccion_pendiente(dia, dias_mes))
    columnas = {}
    for x in METRICAS:
        if metodo == "lineal":
            dias = pd.Series([b - a + 1 for a, b in limites(dias_mes)])
            columnas[x] = acumulado[x] / dia * dias * falta
        else:
            assert forma is not None
            f = forma[x].reset_index(drop=True)
            esperado = float((f * (1 - falta)).sum())   # parte del mes ya vendida
            total = acumulado[x] / esperado if esperado > 0 else 0.0
            columnas[x] = total * f * falta
    return pd.DataFrame(columnas)


def _margen(total: pd.Series) -> float:
    f = float(total["facturacion"])
    return float(total["ganancia_neta"]) / f * 100 if f else 0.0


# ──────────────────────────────────────────────────────────────────────
# Backtest
# ──────────────────────────────────────────────────────────────────────

def backtest(historia: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Una fila por mes, corte y método, con el error contra el cierre real.

    Para proyectar un mes usa SOLO los meses anteriores a ese mes (P6). Los
    dos métodos se miden sobre los mismos meses: si no, el que se midió en
    los meses fáciles ganaría sin mérito.
    """
    filas = []
    for mes in sorted(historia):
        forma = perfil({k: v for k, v in historia.items() if k < mes})
        real = historia[mes].sum()
        if forma is None or not (real > 0).all():
            continue
        dias = len(historia[mes])
        for corte in CORTES_BACKTEST:
            if corte >= dias:              # febrero al día 28 ya terminó
                continue
            acum = historia[mes].loc[:corte].sum()
            for metodo in METODOS:
                total = acum + pendiente(metodo, acum, corte, dias, forma).sum()
                fila = {"periodo": mes, "corte": corte, "metodo": metodo}
                for x in METRICAS:
                    fila[f"error_{x}"] = float(total[x] / real[x] - 1) * 100
                fila["error_margen"] = _margen(total) - _margen(real)
                filas.append(fila)
    return pd.DataFrame(filas)


def precision(bt: pd.DataFrame) -> pd.DataFrame:
    """Error promedio por corte y método, sin signo: pasarse un 10% un mes y
    quedarse corto un 10% al otro es equivocarse 10%, no 0%."""
    if bt.empty:
        return pd.DataFrame()
    errores = [c for c in bt.columns if c.startswith("error_")]
    t = bt.assign(**{c: bt[c].abs() for c in errores})
    r = t.groupby(["corte", "metodo"])[errores].mean()
    r["meses"] = t.groupby(["corte", "metodo"]).size()
    return r.reset_index()


# ──────────────────────────────────────────────────────────────────────
# La proyección del mes en curso
# ──────────────────────────────────────────────────────────────────────

@dataclass
class Proyeccion:
    metodo: str
    motivo: str                      # por qué se usó ese método
    error_historico: float | None    # % promedio en facturación
    real: pd.DataFrame               # por semana: lo ya vendido
    falta: pd.DataFrame              # por semana: lo proyectado

    @property
    def total(self) -> pd.Series:
        return self.real.sum() + self.falta.sum()

    @property
    def margen(self) -> float:
        return _margen(self.total)


@dataclass
class Resultado:
    elegida: Proyeccion
    todas: list[Proyeccion]          # una por método disponible
    perfil: pd.DataFrame | None
    precision: pd.DataFrame
    meses: list[str]                 # los meses cerrados de los que se aprendió


def proyectar_mes(diario: dict[str, pd.DataFrame], periodo: str, dia: int,
                  metodo: str = "auto") -> Resultado:
    """Proyecta `periodo` con lo vendido hasta `dia` y elige el método."""
    if metodo not in ("auto", *METODOS):
        raise ValueError(f"Método inválido: '{metodo}'. Opciones: auto, lineal, semanal")
    historia = {k: v for k, v in diario.items() if k < periodo}
    forma = perfil(historia)
    prec = precision(backtest(historia))

    dias_mes = pd.Period(periodo, freq="M").days_in_month
    tabla = diario.get(periodo, pd.DataFrame(0.0, index=range(1, dias_mes + 1),
                                             columns=list(METRICAS)))
    # Lo posterior al corte se borra: con --hasta 15 no se puede espiar el 16.
    visto = tabla.where(tabla.index.to_series() <= dia, 0.0)
    acum = visto.sum()

    corte = min(CORTES_BACKTEST, key=lambda c: abs(c - dia))
    errores = ({} if prec.empty else
               prec[prec["corte"] == corte].set_index("metodo")["error_facturacion"].to_dict())

    if metodo == "semanal" and forma is None:
        raise ValueError(f"El método semanal necesita al menos {MIN_MESES} meses cerrados "
                         f"desde {cfg.HISTORIA_DESDE}.")
    if metodo != "auto":
        usado, motivo = metodo, "elegido a mano con --metodo"
    elif forma is None:
        usado = "lineal"
        motivo = f"hay menos de {MIN_MESES} meses cerrados de historia para aprender"
    elif not errores:
        usado, motivo = "lineal", "todavía no hay meses suficientes para el backtest"
    else:
        usado = min(METODOS, key=lambda x: errores[x])
        motivo = f"fue el que menos se equivocó en el backtest con corte al día {corte}"

    disponibles = [x for x in METODOS if x == "lineal" or forma is not None]
    todas = [Proyeccion(x, motivo if x == usado else "", errores.get(x), por_semana(visto),
                        pendiente(x, acum, dia, dias_mes, forma)) for x in disponibles]
    return Resultado(next(p for p in todas if p.metodo == usado), todas, forma, prec,
                     sorted(historia)[-cfg.MESES_PERFIL_MAX:])


# ──────────────────────────────────────────────────────────────────────
# Registro de proyecciones
# ──────────────────────────────────────────────────────────────────────

CLAVE = ["periodo", "dia_corte", "canal", "metodo"]
VALORES = ["facturacion", "ganancia_neta", "operaciones", "margen_neto",
           "fact_s1", "fact_s2", "fact_s3", "fact_s4"]


def leer_registro(ruta: Path) -> pd.DataFrame:
    if not ruta.exists():
        return pd.DataFrame(columns=["generado", *CLAVE, "usado", *VALORES])
    return pd.read_csv(ruta, dtype={"periodo": str, "generado": str})


def registrar(ruta: Path, r: Resultado, periodo: str, dia: int, canal: str) -> int:
    """Agrega una fila por método. Devuelve cuántas agregó.

    Solo agrega, nunca edita (P7). Si se vuelve a correr el mismo corte y da
    lo mismo, no repite la fila; si dio distinto (se reparó la planilla), sí.
    """
    previo = leer_registro(ruta)
    nuevas = []
    for p in r.todas:
        semana = (p.real + p.falta)["facturacion"]
        fila = {"generado": date.today().isoformat(), "periodo": periodo, "dia_corte": dia,
                "canal": canal, "metodo": p.metodo, "usado": p is r.elegida,
                **{x: round(float(p.total[x]), 2) for x in METRICAS},
                "margen_neto": round(p.margen, 4),
                **{f"fact_s{i}": round(float(v), 2) for i, v in enumerate(semana, start=1)}}
        igual = previo[(previo[CLAVE] == [fila[c] for c in CLAVE]).all(axis=1)]
        if not igual.empty:
            ultima = igual.iloc[-1]
            if all(abs(float(ultima[c]) - fila[c]) < 0.01 for c in VALORES):
                continue
        nuevas.append(fila)
    if nuevas:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        # mode="a" = append: escribe al final, sin tocar lo que ya estaba.
        pd.DataFrame(nuevas).to_csv(ruta, mode="a", header=not ruta.exists(), index=False)
    return len(nuevas)


def comparar_con_cierre(registro: pd.DataFrame, tabla: pd.DataFrame, periodo: str,
                        canal: str) -> pd.DataFrame:
    """Cada proyección registrada de `periodo` contra lo que pasó de verdad.

    tabla: los días del mes ya cerrado (un valor de diario_por_mes).
    """
    r = registro[(registro["periodo"] == periodo) & (registro["canal"] == canal)]
    real, semana = tabla.sum(), por_semana(tabla)["facturacion"].tolist()
    if r.empty or not (real > 0).all():
        return pd.DataFrame()
    filas = []
    for p in r.sort_values(["dia_corte", "generado"]).to_dict("records"):
        difs = [float(p[f"fact_s{i}"]) - semana[i - 1] for i in range(1, 5)]
        peor = max(range(4), key=lambda i: abs(difs[i]))
        filas.append({
            "generado": p["generado"], "dia_corte": int(p["dia_corte"]),
            "metodo": p["metodo"], "usado": bool(p["usado"]),
            "proyectado": float(p["facturacion"]), "real": float(real["facturacion"]),
            **{f"error_{x}": (float(p[x]) / float(real[x]) - 1) * 100 for x in METRICAS},
            "error_margen": float(p["margen_neto"]) - _margen(real),
            "semana": f"S{peor + 1}", "dif_semana": difs[peor],
        })
    return pd.DataFrame(filas)
