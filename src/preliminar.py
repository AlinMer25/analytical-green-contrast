"""
preliminar.py — Cálculos del análisis preliminar del mes (F6).

Se corre DURANTE el mes, cuando el analista quiera. Compara el tramo del
mes que va (días 1 a D) contra el mismo tramo del mes anterior, proyecta el
cierre y lista lo que hay que reparar en la planilla mientras hay tiempo.

Este archivo solo CALCULA. Dibujar la página HTML es trabajo de
preliminar_html.py: la misma separación que metrics/sections y report.

Spec: docs/05-spec-analisis-preliminar.md
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from . import config as cfg
from . import metrics as m
from . import proyeccion as pry
from . import validate as val
from .ingest import COLUMNAS_NUMERICAS, a_fecha
from .semanas import limites
from .sections import UMBRAL_RELEVANCIA, filtrar_periodo, periodo_anterior

# Las tres dimensiones del bloque "qué acelera y qué frena".
DIMENSIONES = {cfg.PLATAFORMA: "Plataforma", cfg.CATEGORIA: "Categoría",
               cfg.PROVEEDOR: "Proveedor"}


# ──────────────────────────────────────────────────────────────────────
# El resultado: todo lo que la página necesita, ya calculado
# ──────────────────────────────────────────────────────────────────────

@dataclass
class Preliminar:
    periodo: str
    anterior: str
    dia_corte: int
    dias_mes: int
    ventas_analizadas: int
    ventas_excluidas: int
    advertencia_ultimo_dia: str | None
    igual_dia: pd.DataFrame          # B2: métrica · actual · anterior · variación
    proyeccion: pd.DataFrame         # B3: proyección y ritmos necesarios
    movimientos: pd.DataFrame        # B4: aporte de cada plataforma/categoría/proveedor
    diario: pd.DataFrame             # para el gráfico de acumulado diario
    aprendido: pry.Resultado         # F6.1: método, perfil semanal y backtest
    por_mes: dict = field(default_factory=dict)            # días de cada mes, para el registro
    cierre_anterior: pd.DataFrame = field(default_factory=pd.DataFrame)
    previas: pd.DataFrame = field(default_factory=pd.DataFrame)  # otras del mismo mes
    hallazgos: list = field(default_factory=list)          # B5: reglas R01-R17
    revisar: pd.DataFrame = field(default_factory=pd.DataFrame)  # B5: anexo
    actual: pd.DataFrame = field(default_factory=pd.DataFrame)   # tramo actual, calculado

    @property
    def avance(self) -> float:
        """Porcentaje del mes transcurrido."""
        return self.dia_corte / self.dias_mes * 100


# ──────────────────────────────────────────────────────────────────────
# Piezas
# ──────────────────────────────────────────────────────────────────────

def completas(df: pd.DataFrame) -> pd.Series:
    """True para las ventas con TODAS las columnas numéricas cargadas.

    Decisión del 13/11/2026: el número de cliente no cuenta, porque no
    participa de la contabilidad (y no está en COLUMNAS_NUMERICAS).
    Solo se exigen las columnas que la planilla tiene: una columna opcional
    que no existe no puede dejar afuera todas las ventas.
    """
    columnas = [c for c in COLUMNAS_NUMERICAS if c in df.columns]
    return df[columnas].notna().all(axis=1)


def tramo(df: pd.DataFrame, periodo: str, hasta: int) -> pd.DataFrame:
    """Ventas del mes `periodo` entre el día 1 y el día `hasta` inclusive."""
    mes = filtrar_periodo(df, periodo)
    dia = a_fecha(mes[cfg.FECHA]).dt.day
    return mes[dia <= hasta]


def dia_de_corte(df_mes: pd.DataFrame) -> int:
    """La última fecha con ventas cargadas del mes (decisión del 12/12/2026)."""
    return int(a_fecha(df_mes[cfg.FECHA]).dt.day.max())


def advertir_ultimo_dia(df_mes: pd.DataFrame, dia: int) -> str | None:
    """Si el último día tiene muy pocas ventas, probablemente está a medio
    cargar: la proyección saldría baja. No se corrige solo: se avisa."""
    dias = a_fecha(df_mes[cfg.FECHA]).dt.day
    del_dia = int((dias == dia).sum())
    previos = dias[dias < dia]
    if previos.empty:
        return None
    promedio = len(previos) / (dia - 1)       # ventas por día ANTES del último
    if del_dia < promedio * cfg.UMBRAL_DIA_INCOMPLETO:
        return (f"El día {dia} tiene {del_dia} ventas cargadas, contra un promedio "
                f"de {promedio:.0f} por día. Si la carga está incompleta, corré "
                f"con --hasta {dia - 1}.")
    return None


def variacion(actual: float, anterior: float) -> float | None:
    """Variación % con el signo de la dirección. None si no hay base."""
    if not anterior:
        return None
    return (actual - anterior) / abs(anterior) * 100


# ──────────────────────────────────────────────────────────────────────
# Bloques
# ──────────────────────────────────────────────────────────────────────

def comparar_igual_dia(r: dict, r_ant: dict) -> pd.DataFrame:
    """B2: las cinco métricas del tramo actual contra el mismo tramo anterior."""
    filas = []
    for clave, nombre in (("operaciones", "Ventas"), ("ticket_promedio", "Ticket promedio"),
                          ("facturacion", "Facturación"), ("ganancia_neta", "Ganancia neta")):
        filas.append({"metrica": nombre, "actual": r[clave], "anterior": r_ant[clave],
                      "variacion": variacion(r[clave], r_ant[clave]), "unidad": "%"})
    filas.append({"metrica": "Margen neto", "actual": r["margen_neto"],
                  "anterior": r_ant["margen_neto"],
                  "variacion": r["margen_neto"] - r_ant["margen_neto"], "unidad": "pp"})
    return pd.DataFrame(filas)


def proyectar(r: dict, r_mes_anterior: dict, dia: int, dias_mes: int,
              proy: pry.Proyeccion) -> pd.DataFrame:
    """B3: proyección al cierre y ritmo diario necesario.

    La cuenta de la proyección está en proyeccion.py; acá se arma la tabla.
    """
    restantes = dias_mes - dia
    meta = 1 + cfg.META_SUPERAR_PCT / 100
    filas = []
    for clave, nombre in (("facturacion", "Facturación"), ("ganancia_neta", "Ganancia neta"),
                          ("operaciones", "Ventas")):
        acumulado = r[clave]
        total_anterior = r_mes_anterior[clave]
        proyectado = float(proy.total[clave])

        def necesario(objetivo: float) -> float | None:
            if restantes == 0:
                return None                  # el mes ya terminó: no hay ritmo que pedir
            return max(objetivo - acumulado, 0) / restantes

        filas.append({
            "metrica": nombre,
            "acumulado": acumulado,
            "proyeccion": proyectado,
            "mes_anterior": total_anterior,
            "variacion": variacion(proyectado, total_anterior),
            "ritmo_actual": acumulado / dia,
            "ritmo_igualar": necesario(total_anterior),
            "ritmo_superar": necesario(total_anterior * meta),
        })
    # El margen no tiene ritmo diario: sale de dividir las dos proyecciones.
    filas.append({
        "metrica": "Margen neto", "acumulado": r["margen_neto"], "proyeccion": proy.margen,
        "mes_anterior": r_mes_anterior["margen_neto"],
        "variacion": proy.margen - r_mes_anterior["margen_neto"],
        "ritmo_actual": None, "ritmo_igualar": None, "ritmo_superar": None})
    return pd.DataFrame(filas)


def movimientos(actual: pd.DataFrame, anterior: pd.DataFrame) -> pd.DataFrame:
    """B4: cuánto explica cada plataforma, categoría y proveedor de la
    diferencia del canal, a igual día.

    El "aporte" es la diferencia en pesos de facturación. Ordenar por aporte
    y no por variación % evita que un proveedor chico que pasó de 1 a 3
    ventas (+200%) aparezca como lo más importante del mes.
    """
    partes = []
    for columna, etiqueta in DIMENSIONES.items():
        if columna not in actual.columns:
            continue
        a = m.por_dimension(actual, columna) if not actual.empty else pd.DataFrame()
        b = m.por_dimension(anterior, columna) if not anterior.empty else pd.DataFrame()
        t = pd.DataFrame({
            "fact_actual": a.get("facturacion"), "fact_anterior": b.get("facturacion"),
            "margen_actual": a.get("margen_neto"), "margen_anterior": b.get("margen_neto"),
            "part_actual": a.get("participacion"), "part_anterior": b.get("participacion"),
        }).fillna({"fact_actual": 0.0, "fact_anterior": 0.0,
                   "part_actual": 0.0, "part_anterior": 0.0})
        # Relevante en alguno de los dos tramos (mismo umbral que el informe).
        t = t[(t["part_actual"] >= UMBRAL_RELEVANCIA) | (t["part_anterior"] >= UMBRAL_RELEVANCIA)]
        t["aporte"] = t["fact_actual"] - t["fact_anterior"]
        t["variacion"] = [variacion(x, y) for x, y in zip(t["fact_actual"], t["fact_anterior"])]
        t["margen_pp"] = t["margen_actual"] - t["margen_anterior"]
        t["dimension"] = etiqueta
        partes.append(t.rename_axis("nombre").reset_index())
    if not partes:
        return pd.DataFrame()
    return pd.concat(partes, ignore_index=True).sort_values("aporte", ascending=False)


def acumulado_diario(actual: pd.DataFrame, anterior: pd.DataFrame,
                     dia: int, dias_mes: int, proy: pry.Proyeccion) -> pd.DataFrame:
    """Facturación acumulada día por día, del mes en curso y del anterior,
    más la proyección hasta fin de mes. Alimenta el gráfico principal."""
    def por_dia(df: pd.DataFrame, hasta: int) -> pd.Series:
        if df.empty:
            return pd.Series(0.0, index=range(1, hasta + 1))
        d = m.calcular(df) if m.C_BASE not in df.columns else df
        dias = a_fecha(d[cfg.FECHA]).dt.day
        diaria = d.groupby(dias)[m.C_BASE].sum()
        return diaria.reindex(range(1, hasta + 1), fill_value=0.0).cumsum()

    ant = por_dia(anterior, int(a_fecha(anterior[cfg.FECHA]).dt.day.max())
                  if not anterior.empty else dias_mes)
    act = por_dia(actual, dia)
    # Lo que falta de cada semana, repartido parejo entre los días que le quedan.
    proyectado, acumulado = {dia: float(act.iloc[-1])}, float(act.iloc[-1])
    for (desde, hasta), monto in zip(limites(dias_mes), proy.falta["facturacion"]):
        faltan = range(max(desde, dia + 1), hasta + 1)
        for d in faltan:
            acumulado += float(monto) / len(faltan)
            proyectado[d] = acumulado
    t = pd.DataFrame({"dia": range(1, dias_mes + 1)})
    t["actual"] = t["dia"].map(act)
    t["anterior"] = t["dia"].map(ant)
    t["proyeccion"] = t["dia"].map(proyectado)
    return t


# ──────────────────────────────────────────────────────────────────────
# Todo junto
# ──────────────────────────────────────────────────────────────────────

def analizar(df: pd.DataFrame, periodo: str | None = None,
             hasta: int | None = None, metodo: str = "auto") -> Preliminar:
    """Arma el análisis preliminar completo.

    periodo: 'AAAA-MM'. Por defecto, el mes de la última venta cargada.
    hasta:   día de corte. Por defecto, la última fecha con ventas del mes.
    metodo:  'auto' (el que ganó el backtest), 'lineal' o 'semanal'.
    """
    if periodo is None:
        periodo = str(a_fecha(df[cfg.FECHA]).max().strftime("%Y-%m"))
    mes = filtrar_periodo(df, periodo)
    if mes.empty:
        raise ValueError(f"No hay ventas cargadas en {periodo}.")

    dia = hasta or dia_de_corte(mes)
    dias_mes = pd.Period(periodo, freq="M").days_in_month
    if not 1 <= dia <= dias_mes:
        raise ValueError(f"--hasta tiene que estar entre 1 y {dias_mes}.")
    anterior = periodo_anterior(periodo)
    dias_mes_ant = pd.Period(anterior, freq="M").days_in_month

    # B5 corre sobre TODAS las filas del tramo: las incompletas son justamente
    # las que hay que reparar.
    tramo_todo = tramo(df, periodo, dia)
    hallazgos = val.validar(tramo_todo)
    revisar = val.filas_a_revisar(tramo_todo, hallazgos)

    # Las métricas, solo con ventas completas (de los dos meses).
    ok = df[completas(df)]
    actual = m.calcular(tramo(ok, periodo, dia))
    previo = m.calcular(tramo(ok, anterior, min(dia, dias_mes_ant)))
    mes_anterior_entero = m.calcular(filtrar_periodo(ok, anterior))

    vacio = {k: 0.0 for k in ("operaciones", "ticket_promedio", "facturacion",
                              "ganancia_neta", "margen_neto")}
    r = m.resumen(actual) if not actual.empty else vacio
    r_ant = m.resumen(previo) if not previo.empty else vacio
    r_mes_ant = m.resumen(mes_anterior_entero) if not mes_anterior_entero.empty else vacio

    por_mes = pry.diario_por_mes(ok)
    aprendido = pry.proyectar_mes(por_mes, periodo, dia, metodo)

    return Preliminar(
        aprendido=aprendido, por_mes=por_mes,
        periodo=periodo, anterior=anterior, dia_corte=dia, dias_mes=dias_mes,
        ventas_analizadas=len(actual),
        ventas_excluidas=len(tramo_todo) - len(actual),
        advertencia_ultimo_dia=None if hasta else advertir_ultimo_dia(mes, dia),
        igual_dia=comparar_igual_dia(r, r_ant),
        proyeccion=proyectar(r, r_mes_ant, dia, dias_mes, aprendido.elegida),
        movimientos=movimientos(actual, previo),
        diario=acumulado_diario(actual, mes_anterior_entero, dia, dias_mes,
                                aprendido.elegida),
        hallazgos=hallazgos, revisar=revisar, actual=actual,
    )


# ──────────────────────────────────────────────────────────────────────
# Línea de comandos
# ──────────────────────────────────────────────────────────────────────

def generar(archivo, periodo: str | None = None, canal: str = "ambos",
            hasta: int | None = None, salida=None, metodo: str = "auto"):
    """De la planilla a la página HTML.

    Con canal='ambos' arma tres paneles (todo el canal, Canal Verde y Stock
    Verde), todos con el MISMO período y el MISMO día de corte, para que
    cambiar de pestaña compare lo mismo.
    """
    from pathlib import Path

    from .ingest import cargar_ventas, filtrar_canal
    from .preliminar_html import escribir   # import local: el HTML importa este módulo

    df = cargar_ventas(archivo)
    todo = analizar(filtrar_canal(df, canal), periodo, hasta, metodo)
    analisis = {canal: todo}
    if canal == "ambos":
        for sub in ("canal_verde", "stock_verde"):
            del_sub = filtrar_canal(df, sub)
            if filtrar_periodo(del_sub, todo.periodo).empty:
                continue                   # no vendió en el mes: sin pestaña
            try:
                analisis[sub] = analizar(del_sub, todo.periodo, todo.dia_corte, metodo)
            except ValueError:
                # Sin historia propia para el método pedido: usa el automático.
                analisis[sub] = analizar(del_sub, todo.periodo, todo.dia_corte)

    nombre = f"Preliminar_{todo.periodo}_d{todo.dia_corte:02d}"
    nombre += "" if canal == "ambos" else f"_{canal}"
    salida = Path(salida) if salida else cfg.DIR_SALIDA / f"{nombre}.html"

    # El registro vive al lado de la página. Primero se lee (para comparar) y
    # se agrega al final, cuando la página ya se escribió bien.
    ruta_registro = salida.parent / "proyecciones" / "registro.csv"
    registro = pry.leer_registro(ruta_registro)
    for clave, p in analisis.items():
        if p.anterior in p.por_mes:
            p.cierre_anterior = pry.comparar_con_cierre(
                registro, p.por_mes[p.anterior], p.anterior, clave)
        p.previas = registro[(registro["periodo"] == p.periodo) & (registro["canal"] == clave)
                             & (registro["dia_corte"] < p.dia_corte)]
    ruta = escribir(analisis, salida)
    for clave, p in analisis.items():
        pry.registrar(ruta_registro, p.aprendido, p.periodo, p.dia_corte, clave)
    return ruta, todo


def main() -> None:
    import argparse

    p = argparse.ArgumentParser(description="Análisis preliminar del mes en curso.")
    p.add_argument("--archivo", required=True, help="Planilla .xlsx de ventas")
    p.add_argument("--mes", help="AAAA-MM. Por defecto, el mes de la última venta cargada")
    p.add_argument("--canal", default="ambos", choices=["ambos", "canal_verde", "stock_verde"])
    p.add_argument("--hasta", type=int,
                   help="Día de corte. Por defecto, la última fecha con ventas del mes")
    p.add_argument("--metodo", default="auto", choices=["auto", *pry.METODOS],
                   help="Método de proyección. auto = el que ganó el backtest")
    a = p.parse_args()

    try:
        ruta, todo = generar(a.archivo, a.mes, a.canal, a.hasta, metodo=a.metodo)
    except PermissionError as e:
        raise SystemExit(f"No se pudo guardar {e.filename}. ¿Está abierto en el navegador "
                         "o en otro programa? Cerralo y volvé a correr el comando.")
    except ValueError as e:
        raise SystemExit(str(e))
    print(f"Análisis preliminar generado: {ruta}")
    e = todo.aprendido.elegida
    print(f"Proyección: método {e.metodo} ({e.motivo})")
    if todo.advertencia_ultimo_dia:
        print(f"Atención: {todo.advertencia_ultimo_dia}")


if __name__ == "__main__":
    main()
