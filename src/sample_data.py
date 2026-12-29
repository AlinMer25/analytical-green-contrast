"""
sample_data.py — Genera el dataset sintético que se publica en el repositorio.

Sin esto, el repositorio sería código que nadie puede ejecutar: los datos
reales no se publican y el motor sin datos no demuestra nada.

El escenario es ficticio: conserva el esquema de entrada y cubre ambos
regímenes y subcanales, el envío incluido y distintos niveles de margen.
Los conteos, proporciones, tickets, nombres y márgenes son parámetros
inventados para la demo, no estimaciones de un comercio existente.
Con la misma semilla se reproducen las mismas filas.

Uso:
    python -m src.sample_data
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as cfg

SEMILLA = 731

# Parámetros ficticios para ejercitar las distintas ramas del motor.
PROPORCION_NEGRO = 0.62
PROPORCION_STOCK_VERDE = 0.44
OPERACIONES_POR_MES = {
    "Abril": 180, "Mayo": 305, "Junio": 275,
    "Julio": 360, "Agosto": 320, "Septiembre": 430,
}

# (plataforma ficticia, peso de muestreo, envío incluido)
PLATAFORMAS = [
    ("Marketplace A", 0.28, False),
    ("Marketplace B", 0.24, False),
    ("Marketplace C", 0.18, False),
    ("Marketplace D", 0.14, False),
    ("Marketplace E · envío incluido", 0.10, True),
    ("Marketplace F · envío incluido", 0.06, True),
]

# (categoría, ticket típico, margen típico, desvío del margen)
CATEGORIAS = [
    ("Cocción",                     360_000, 0.291, 0.035),
    ("Tecnologia",                  875_000, 0.212, 0.04),
    ("Electrodomésticos",           690_000, 0.257, 0.035),
    ("Pequeños Electro",             95_000, 0.233, 0.05),
    ("Muebles",                     285_000, 0.305, 0.04),
    ("Herramientas y Construcción", 130_000, 0.273, 0.045),
    ("Climatización",               510_000, 0.245, 0.04),
    ("Aire Libre",                  190_000, 0.296, 0.045),
]
PROVEEDORES = {
    "Cocción": "Proveedor A (línea blanca)",
    "Tecnologia": "Proveedor B (tecnología)",
    "Electrodomésticos": "Proveedor C (electro)",
    "Pequeños Electro": "Proveedor D (pequeños electro)",
    "Muebles": "Proveedor E (muebles)",
    "Herramientas y Construcción": "Proveedor F (pinturería)",
    "Climatización": "Proveedor G (climatización)",
    "Aire Libre": "Proveedor H (aire libre)",
}

METODOS_ENVIO = ["Entrega local", "Correo A", "Transporte B", "Retiro"]


def generar(semilla: int = SEMILLA) -> pd.DataFrame:
    """Construye el dataset sintético completo."""
    rng = np.random.default_rng(semilla)
    filas = []
    numero_mes = {"Abril": 4, "Mayo": 5, "Junio": 6,
                  "Julio": 7, "Agosto": 8, "Septiembre": 9}

    pesos_plataforma = np.array([p[1] for p in PLATAFORMAS])
    pesos_plataforma = pesos_plataforma / pesos_plataforma.sum()

    for mes, cantidad in OPERACIONES_POR_MES.items():
        for _ in range(cantidad):
            cat, ticket_tipico, margen_tipico, desvio = CATEGORIAS[
                rng.integers(len(CATEGORIAS))]
            i_plat = rng.choice(len(PLATAFORMAS), p=pesos_plataforma)
            plataforma, _, es_envio_gratis = PLATAFORMAS[i_plat]

            es_negro = rng.random() < PROPORCION_NEGRO
            regimen = cfg.REGIMEN_NEGRO if es_negro else cfg.REGIMEN_BLANCO
            alicuota = 10.5 if cat == "Cocción" else 21.0
            factor_iva = 1 + alicuota / 100

            cantidad_vendida = 1 if rng.random() < 0.93 else 2
            monto = float(np.round(
                rng.lognormal(np.log(ticket_tipico), 0.45) * cantidad_vendida, 2))
            monto_sin_iva = round(monto / factor_iva, 2)
            base = monto if es_negro else monto_sin_iva

            # El envío gratis deprime el margen: el flete está en el precio
            # pero no siempre alcanza a cubrirlo. Es el fenómeno que el
            # motor tiene que poder detectar sobre este dataset.
            margen_objetivo = margen_tipico + rng.normal(0, desvio)
            if es_envio_gratis:
                margen_objetivo -= 0.045

            comision_pct = float(np.round(rng.uniform(8, 22), 2))
            comision = round(monto * comision_pct / 100, 2)
            iibb = round(base * cfg.TASA_IIBB, 2) if not es_negro else 0.0

            costo_envio = float(np.round(
                rng.uniform(0.02, 0.06) * min(monto, 900_000), 2))
            pago_envio = 0.0 if es_envio_gratis else round(
                costo_envio * rng.uniform(0.6, 1.3), 2)
            dif_envio = round(pago_envio - costo_envio, 2)
            envio_aplicado = dif_envio if not es_negro else dif_envio / cfg.IVA_ENVIO

            # Se despeja el costo para que la fila alcance el margen buscado.
            ganancia_neta = round(base * margen_objetivo, 2)
            ganancia_bruta = round(ganancia_neta - envio_aplicado, 2)
            costo_sin_iva = round(base - iibb - comision - ganancia_bruta, 2)
            costo_total = round(costo_sin_iva * factor_iva, 2)

            dia = int(rng.integers(1, 29))
            filas.append({
                cfg.MES: mes,
                cfg.FECHA: f"{dia:02d}/{numero_mes[mes]:02d}/2026",
                cfg.CANTIDAD: cantidad_vendida,
                cfg.CLIENTE_ID: f"{rng.integers(100000, 999999)}",
                cfg.SKU: f"SKU{rng.integers(1000, 9999)}",
                cfg.PRODUCTO: f"{cat} modelo {rng.integers(100, 999)}",
                cfg.REGIMEN: regimen,
                cfg.PLATAFORMA: plataforma,
                cfg.METODO_ENVIO: METODOS_ENVIO[rng.integers(len(METODOS_ENVIO))],
                cfg.CANAL: (cfg.STOCK_VERDE if rng.random() < PROPORCION_STOCK_VERDE
                            else cfg.CANAL_VERDE),
                cfg.CATEGORIA: cat,
                cfg.SUBCATEGORIA: cat,
                cfg.SUBCATEGORIA_1: cat,
                cfg.PROVEEDOR: PROVEEDORES[cat],
                cfg.FINANCIACION: "Sin Financiación",
                cfg.IVA: alicuota,
                cfg.CALCULO_IVA: factor_iva,
                cfg.PRECIO_UNITARIO: round(monto / cantidad_vendida, 2),
                cfg.MONTO: monto,
                cfg.MONTO_SIN_IVA: monto_sin_iva,
                cfg.COMISION_PCT: comision_pct,
                cfg.COMISION_PESOS: comision,
                cfg.COSTO_UNITARIO: round(costo_total / cantidad_vendida, 2),
                cfg.COSTO_TOTAL: costo_total,
                cfg.COSTO_SIN_IVA: costo_sin_iva,
                cfg.IIBB: iibb,
                cfg.GANANCIA_BRUTA: ganancia_bruta,
                cfg.MARGEN_BRUTO: round(ganancia_bruta / base, 4),
                cfg.PAGO_ENVIO: pago_envio,
                cfg.COSTO_ENVIO: costo_envio,
                cfg.DIFERENCIA_ENVIO: dif_envio,
                cfg.DIFERENCIA_ENVIO_SIN_IVA: round(dif_envio / cfg.IVA_ENVIO, 2),
                cfg.GANANCIA_NETA: ganancia_neta,
                cfg.MARGEN_NETO: round(ganancia_neta / base, 4),
            })

    return pd.DataFrame(filas)


def escribir(ruta=None, semilla: int = SEMILLA):
    """Genera el dataset y lo escribe como .xlsx en data/sample/."""
    ruta = ruta or (cfg.DIR_MUESTRA / "ventas_sinteticas.xlsx")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    df = generar(semilla)
    df.to_excel(ruta, sheet_name=cfg.HOJA_VENTAS, index=False)
    return ruta, df


if __name__ == "__main__":
    ruta, df = escribir()
    print(f"{len(df)} operaciones escritas en {ruta}")