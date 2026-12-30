"""
validate.py — Las reglas de calidad de datos del diccionario, en código.

El diccionario de métricas define doce reglas que marcan una fila como
"revisar". Hasta ahora se aplicaban a ojo. Acá corren solas sobre cada carga.

El origen de todas ellas es un caso real: en el informe de mayo, una heladera
figuró con 74% de margen por un costo mal cargado. Se detectó a mano, de
casualidad. La regla 1 existe para que eso no dependa de la suerte.

Cada regla devuelve las filas que la incumplen, con su severidad. Ninguna
corrige nada por su cuenta: marcar es automático, decidir es de la persona.

Referencia: docs/03-diccionario-de-metricas.md, hoja "Validaciones"
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from . import config as cfg
from .ingest import COLUMNAS_NUMERICAS, a_fecha
from . import metrics as m

ALTA, MEDIA, BAJA = "alta", "media", "baja"


@dataclass
class Hallazgo:
    """Resultado de una regla sobre un conjunto de datos."""
    id: str
    nombre: str
    severidad: str
    accion: str
    filas: pd.DataFrame = field(repr=False)

    @property
    def cantidad(self) -> int:
        return len(self.filas)


# ──────────────────────────────────────────────────────────────────────
# Qué venta se cuenta y cuál no
# ──────────────────────────────────────────────────────────────────────
# Un solo criterio para el informe y el preliminar (decisión del 30/12/2026):
# solo dejan afuera a una venta los datos que cambian el resultado. Número y
# nombre de cliente, ID de orden, categoría, proveedor, etc. NO están acá: si
# faltan, la venta se cuenta igual y el anexo avisa que hay que completarlos.

# Vacío o cero es lo mismo que "falta": la búsqueda del costo devuelve $0,00
# cuando no encuentra el producto, y no existe una venta con costo cero.
MAYORES_QUE_CERO = [cfg.CANTIDAD, cfg.PRECIO_UNITARIO, cfg.MONTO, cfg.MONTO_SIN_IVA,
                    cfg.COSTO_UNITARIO, cfg.COSTO_TOTAL, cfg.COSTO_SIN_IVA]
# Acá el cero es un valor válido (por ejemplo, IIBB en Negro); el vacío no.
NO_VACIAS = [c for c in COLUMNAS_NUMERICAS
             if c not in MAYORES_QUE_CERO and c not in (cfg.IVA, cfg.CALCULO_IVA)]


def datos_faltantes(df: pd.DataFrame) -> pd.Series:
    """Por venta, qué datos clave le faltan ('Costo Unitario, IVA').

    Texto vacío = la venta está completa y se cuenta. Solo se exigen las
    columnas que la planilla tiene.
    """
    faltas = {"Fecha": a_fecha(df[cfg.FECHA]).isna(),
              # Sin régimen no se sabe si descontar IVA e IIBB.
              "Facturación (Blanco o Negro)":
                  ~df[cfg.REGIMEN].isin([cfg.REGIMEN_BLANCO, cfg.REGIMEN_NEGRO])}
    if cfg.CALCULO_IVA in df.columns:
        faltas["IVA"] = ~pd.to_numeric(df[cfg.CALCULO_IVA]).round(3).isin(cfg.FACTORES_IVA_VALIDOS)
    for c in MAYORES_QUE_CERO:
        if c in df.columns:
            faltas[c] = df[c].isna() | (df[c] <= 0)
    for c in NO_VACIAS:
        if c in df.columns:
            faltas[c] = df[c].isna()
    # Si falta el costo unitario, también faltan los que salen de él: se
    # nombra solo el origen, que es la única celda que hay que corregir.
    if cfg.COSTO_UNITARIO in faltas:
        for derivada in (cfg.COSTO_TOTAL, cfg.COSTO_SIN_IVA):
            if derivada in faltas:
                faltas[derivada] = faltas[derivada] & ~faltas[cfg.COSTO_UNITARIO]
    tabla = pd.DataFrame(faltas, index=df.index).fillna(True).astype(bool)
    return pd.Series([", ".join(c for c, falta in zip(tabla.columns, fila) if falta)
                      for fila in tabla.to_numpy()], index=df.index, dtype=object)


def completas(df: pd.DataFrame) -> pd.Series:
    """True para las ventas que se cuentan."""
    return datos_faltantes(df) == ""


# ──────────────────────────────────────────────────────────────────────
# Las reglas
# ──────────────────────────────────────────────────────────────────────
# Cada una recibe el DataFrame ya calculado y devuelve una máscara booleana:
# una serie de Verdadero/Falso del mismo largo, con Verdadero en las filas
# que incumplen. Es la forma de pandas de decir "estas filas".

def _r01_margen_neto_fuera_de_rango(d):
    return (d[m.C_MARGEN_NETO] < cfg.MARGEN_NETO_MIN) | (d[m.C_MARGEN_NETO] > cfg.MARGEN_NETO_MAX)

def _r02_margen_bruto_implausible(d):
    return d[m.C_MARGEN_BRUTO] > cfg.MARGEN_BRUTO_MAX

def _r03_ganancia_sin_margen(d):
    return (d[m.C_GANANCIA_NETA] > 0) & (d[m.C_MARGEN_NETO] == 0)

def _r04_monto_vacio(d):
    return d[cfg.MONTO].isna() | (d[cfg.MONTO] <= 0)

def _r17_costo_cero(d):
    """Costo unitario en cero o vacío.

    La planilla busca el costo en la hoja Costos; si no encuentra el
    producto, deja $0,00 por defecto y no da error. La venta queda con
    margen de casi 100% y infla la ganancia del mes sin que nada falle.

    No estaba en el diccionario. La encontró Marcos revisando el anexo
    (venta de noviembre 2026 con costo $0,00).
    """
    return d[cfg.COSTO_UNITARIO].isna() | (d[cfg.COSTO_UNITARIO] <= 0)

def _r05_costo_mayor_que_ingreso(d):
    return d[m.C_COSTO_SIN_IVA] > (d[m.C_BASE] - d[m.C_COMISION])

def _r06_mes_no_coincide_con_fecha(d):
    fecha = a_fecha(d[cfg.FECHA])        # un solo criterio de fechas en todo el motor
    meses = {1:"Enero",2:"Febrero",3:"Marzo",4:"Abril",5:"Mayo",6:"Junio",7:"Julio",
             8:"Agosto",9:"Septiembre",10:"Octubre",11:"Noviembre",12:"Diciembre"}
    real = fecha.dt.month.map(meses)
    return real.notna() & (real != d[cfg.MES])

def _r07_fuga_de_flete_alta(d):
    return d[m.C_DIF_ENVIO] < cfg.FUGA_ENVIO_ALERTA

def _r08_cliente_sin_id(d):
    if cfg.CLIENTE_ID not in d.columns:
        return pd.Series(False, index=d.index)
    c = d[cfg.CLIENTE_ID].astype("string").str.strip()
    return c.isna() | (c == "")

def _r09_producto_sin_categoria(d):
    c = d[cfg.CATEGORIA].astype("string").str.strip()
    return c.isna() | (c == "")

def _r10_venta_cancelada(d):
    # El diccionario pide excluir Devoluciones y Notas de Crédito, pero la
    # planilla no tiene una columna de tipo de comprobante: las canceladas se
    # depuran a mano antes de analizar. La regla queda declarada y sin
    # implementar, que es más honesto que fingir que se verifica.
    return pd.Series(False, index=d.index)

def _r11_duplicado_exacto(d):
    claves = [c for c in (cfg.FECHA, cfg.CLIENTE_ID, cfg.SKU, cfg.MONTO) if c in d.columns]
    return d.duplicated(subset=claves, keep=False) & d[cfg.MONTO].notna()

def _r12_comision_fuera_de_rango(d):
    return (d[cfg.COMISION_PCT] < 0) | (d[cfg.COMISION_PCT] > cfg.COMISION_PCT_MAX)

# Reglas 13 a 16: no están en el diccionario original. Nacen de problemas
# detectados al perfilar los datos reales.

def _r13_envio_no_derivable(d):
    """La diferencia de envío no se deriva de sus propios insumos.

    Marca las filas donde 'Pago x Envío' se completó copiando el costo. El
    valor de 'Diferencia Envío' es el correcto; el insumo es el contaminado.
    """
    if m.C_DIF_ENVIO_RECALC not in d.columns:
        return pd.Series(False, index=d.index)
    return (d[m.C_DIF_ENVIO_RECALC] - d[cfg.DIFERENCIA_ENVIO]).abs() > 1

def _r15_factor_iva_invalido(d):
    """El factor de IVA no es 1,105 ni 1,21.

    Cuando vale 1, el costo no se netea de IVA y el margen queda
    distorsionado: hacia arriba si además falta el costo, hacia abajo si el
    costo está cargado. Nada falla, el número sale mal y nadie lo ve.

    No estaba en el diccionario. Apareció al revisar los valores que toma
    esa columna en los datos reales.
    """
    v = d[cfg.CALCULO_IVA]
    return v.isna() | ~v.round(3).isin(cfg.FACTORES_IVA_VALIDOS)


def _r16_error_de_formula(d):
    """La fila tiene una o más celdas con error de fórmula.

    #¡REF!, #¡VALOR!, #¡DIV/0!, #N/A y compañía. El motor no puede calcular
    sobre ellas: si la celda es un monto, la venta queda fuera del total.
    Severidad alta porque el número del informe sale mal sin que nada falle.
    """
    if cfg.ERRORES_FORMULA not in d.columns:
        return pd.Series(False, index=d.index)
    return d[cfg.ERRORES_FORMULA].astype("string").str.len().fillna(0) > 0


def _r18_fecha_mal_tipeada(d):
    """La fecha no se puede leer, es imposible o desentona con sus vecinas.

    Una venta sin fecha válida no cae en ningún mes: desaparece de todos los
    informes y de este mismo anexo, que se arma por mes. Por eso es la única
    regla que se corre sobre la planilla entera (ver validar_periodo).

    Apareció el 30/12/2026, con un "1/09/20206" y un "25/10/0206" reales.
    """
    return d[cfg.FECHA_MAL].astype("string").str.len().fillna(0) > 0


def _r19_no_se_cuenta(d):
    """Le falta un dato clave: queda fuera de los números (ver datos_faltantes)."""
    return ~completas(d)


def _r14_sin_canal(d):
    c = d[cfg.CANAL].astype("string").str.strip()
    return c.isna() | (c == "")


REGLAS = [
    ("R01", "Margen neto fuera de rango", ALTA,
     "Revisar la carga de costo o precio. Es el caso de la heladera.",
     _r01_margen_neto_fuera_de_rango),
    ("R02", "Margen bruto implausible", MEDIA,
     "Verificar el costo unitario cargado.", _r02_margen_bruto_implausible),
    ("R03", "Ganancia positiva con margen cero", MEDIA,
     "Posible división por cero o monto vacío.", _r03_ganancia_sin_margen),
    ("R04", "Monto vacío o cero", ALTA,
     "Venta sin ingreso: excluir o corregir.", _r04_monto_vacio),
    ("R05", "Costo mayor que el ingreso neto de comisión", MEDIA,
     "Venta a pérdida: confirmar si es real o un error de carga.",
     _r05_costo_mayor_que_ingreso),
    ("R06", "Mes declarado distinto del mes de la fecha", MEDIA,
     "Corregir la etiqueta de mes.", _r06_mes_no_coincide_con_fecha),
    ("R07", "Pérdida de flete elevada", BAJA,
     "Normal pero conviene monitorear.", _r07_fuga_de_flete_alta),
    ("R08", "Cliente sin identificador", BAJA,
     "Completar por cruce. Tarea de mantenimiento.", _r08_cliente_sin_id),
    ("R09", "Producto sin categoría", MEDIA,
     "Asignar categoría para no perder la fila en los agrupamientos.",
     _r09_producto_sin_categoria),
    ("R10", "Venta cancelada mezclada", ALTA,
     "SIN IMPLEMENTAR: la planilla no registra el tipo de comprobante.",
     _r10_venta_cancelada),
    ("R11", "Duplicado exacto", MEDIA,
     "Verificar doble carga de la misma venta.", _r11_duplicado_exacto),
    ("R12", "Comisión fuera de rango", MEDIA,
     "Verificar; las comisiones típicas van de 5% a 20%, más con cuotas.",
     _r12_comision_fuera_de_rango),
    ("R13", "Diferencia de envío no derivable de sus insumos", MEDIA,
     "'Pago x Envío' se completó copiando el costo. Ver el instructivo de reparación.",
     _r13_envio_no_derivable),
    ("R14", "Operación sin canal asignado", MEDIA,
     "Completar con Canal Verde o Stock Verde.", _r14_sin_canal),
    ("R15", "Factor de IVA inválido", ALTA,
     "Asignar la alícuota del producto (10,5% o 21%). Sin ella el costo no "
     "se netea de IVA y el margen sale mal sin que nada falle.",
     _r15_factor_iva_invalido),
    ("R16", "Celda con error de fórmula", ALTA,
     "Corregir la fórmula en la planilla. La columna '_errores_formula' "
     "dice qué celda y qué error.", _r16_error_de_formula),
    ("R17", "Costo unitario en cero o vacío", ALTA,
     "Cargar el producto en la hoja Costos (la búsqueda no lo encontró y "
     "dejó $0,00). Hasta que tenga costo, la venta no se cuenta.",
     _r17_costo_cero),
    ("R18", "Fecha mal tipeada", ALTA,
     "Corregir la fecha en la planilla. Mientras tanto, la venta puede no "
     "contarse en ningún mes o contarse en el equivocado.",
     _r18_fecha_mal_tipeada),
    ("R19", "Venta que no se cuenta por falta de un dato clave", ALTA,
     "Completar el dato que indica el anexo y volver a generar. Hasta entonces, "
     "la venta queda fuera de la facturación, la ganancia y el margen.",
     _r19_no_se_cuenta),
]


# ──────────────────────────────────────────────────────────────────────
# Ejecución
# ──────────────────────────────────────────────────────────────────────

def validar(df: pd.DataFrame, columnas_muestra: list[str] | None = None
            ) -> list[Hallazgo]:
    """Corre todas las reglas y devuelve solo las que encontraron algo."""
    if m.C_MARGEN_NETO not in df.columns:
        df = m.calcular(df)

    if columnas_muestra is None:
        columnas_muestra = [c for c in (cfg.MES, cfg.FECHA, cfg.PLATAFORMA,
                                        cfg.PRODUCTO, cfg.MONTO, m.C_MARGEN_NETO,
                                        cfg.ERRORES_FORMULA)
                            if c in df.columns]

    hallazgos = []
    for id_, nombre, sev, accion, regla in REGLAS:
        try:
            mascara = regla(df).fillna(False)
        except KeyError:
            continue  # la columna no está en este dataset: la regla no aplica
        if mascara.any():
            hallazgos.append(Hallazgo(id_, nombre, sev, accion,
                                      df.loc[mascara, columnas_muestra]))
    return hallazgos


def validar_periodo(del_periodo: pd.DataFrame, todo: pd.DataFrame) -> list[Hallazgo]:
    """Las reglas sobre el período, y la R18 sobre la planilla entera.

    Una fecha rota no pertenece a ningún mes, así que se avisa en todos los
    informes hasta que se corrija.
    """
    hallazgos = [h for h in validar(del_periodo) if h.id != "R18"]
    return hallazgos + [h for h in validar(todo) if h.id == "R18"]


def filas_a_revisar(df: pd.DataFrame, hallazgos: list[Hallazgo]) -> pd.DataFrame:
    """Una fila por venta con problemas, con lo necesario para encontrarla
    en la planilla y saber qué arreglar.

    Uso INTERNO: trae número y nombre de cliente. Nunca va al modo público.

    Columnas: fila de la planilla, fecha, ID de orden, número y nombre de
    cliente, producto y la lista de problemas. Para los errores de fórmula
    dice qué celda y qué error ("Costo Total: #REF!").
    """
    problemas: dict = {}
    faltan = datos_faltantes(df)
    orden = {ALTA: 0, MEDIA: 1, BAJA: 2}
    for h in sorted(hallazgos, key=lambda x: orden[x.severidad]):
        for i in h.filas.index:
            texto = f"{h.id} {h.nombre.lower()}"
            if h.id == "R16" and cfg.ERRORES_FORMULA in df.columns:
                texto = f"R16 {df.at[i, cfg.ERRORES_FORMULA]}"
            if h.id == "R19":
                texto = f"R19 no se cuenta, falta: {faltan[i]}"
            if h.id == "R18":
                texto = f"R18 fecha {df.at[i, cfg.FECHA_MAL]}".replace("fecha sin", "sin")
            problemas.setdefault(i, []).append(texto)

    columnas = {cfg.FILA_PLANILLA: "Fila", cfg.FECHA: "Fecha", cfg.ID_ORDEN: "ID Order",
                cfg.CLIENTE_ID: "Nro de cliente", cfg.CLIENTE_NOMBRE: "Cliente",
                cfg.PRODUCTO: "Producto"}
    presentes = [c for c in columnas if c in df.columns]
    if not problemas:
        return pd.DataFrame(columns=[columnas[c] for c in presentes] + ["Qué revisar"])

    t = df.loc[list(problemas), presentes].rename(columns=columnas)
    t["Qué revisar"] = ["; ".join(problemas[i]) for i in problemas]
    if "Fecha" in t.columns:
        t["Fecha"] = a_fecha(t["Fecha"]).dt.strftime("%d/%m/%Y")   # mismo criterio de fechas
    if "Fila" in t.columns:
        t = t.sort_values("Fila")
    return t.fillna("—").astype(str).reset_index(drop=True)


def informe(df: pd.DataFrame) -> pd.DataFrame:
    """Tabla resumen de la validación, ordenada por severidad."""
    orden = {ALTA: 0, MEDIA: 1, BAJA: 2}
    filas = [{
        "regla": h.id, "severidad": h.severidad, "filas": h.cantidad,
        "%": round(h.cantidad / len(df) * 100, 2),
        "descripcion": h.nombre, "accion": h.accion,
    } for h in validar(df)]

    if not filas:
        return pd.DataFrame(columns=["regla","severidad","filas","%",
                                     "descripcion","accion"])
    t = pd.DataFrame(filas)
    return t.sort_values(["severidad", "filas"],
                         key=lambda s: s.map(orden) if s.name == "severidad" else -s,
                         ).reset_index(drop=True)


def hay_bloqueantes(df: pd.DataFrame) -> bool:
    """Verdadero si hay hallazgos de severidad alta.

    Pensado para que el generador de informes se detenga antes de producir
    un documento sobre datos que ya se sabe que están mal.
    """
    return any(h.severidad == ALTA for h in validar(df))