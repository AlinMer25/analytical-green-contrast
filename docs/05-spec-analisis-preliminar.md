# 05 · Spec del análisis preliminar del mes (F6)

**Versión 1.0 · aprobada el 13/12/2026**

## 1. Para qué

El informe ejecutivo se arma al cierre, con el mes terminado. El análisis preliminar se corre **durante el mes**, cuando el analista quiera, y sirve para tres cosas:

1. **Entender la tendencia antes del cierre:** cómo viene el mes contra el anterior, a igual día.
2. **Anticipar el resultado:** dónde terminaría el mes al ritmo actual y qué ritmo hace falta para igualar o superar el anterior.
3. **Limpiar los datos con tiempo:** las filas a reparar aparecen mientras todavía se pueden corregir, no después de entregar el informe.

No reemplaza al informe ni se publica. Es una herramienta interna del analista para pensar.

## 2. Entrada y parámetros

Usa la misma planilla y el mismo código de lectura, validación y cálculo que el informe (`ingest`, `validate`, `metrics`). **Un mismo dato da el mismo número en los dos productos.**

```bash
python -m src.preliminar --archivo data/raw/ventas26.xlsx
```

| Parámetro | Valor por defecto | Para qué |
|---|---|---|
| `--archivo` | (obligatorio) | La planilla |
| `--mes AAAA-MM` | El mes de la última venta cargada | Analizar otro mes |
| `--canal` | `ambos` | Igual que en el informe |
| `--hasta DD` | La última fecha con ventas del mes | Forzar el día de corte si el último día está cargado a medias |

### Fecha de corte (decisión del 12/12/2026)

El análisis cuenta **hasta la última fecha con ventas cargadas** del mes (D).

**Riesgo declarado:** si ese día está cargado a medias, el ritmo diario y la proyección salen bajos. Para que no pase sin aviso, el motor compara las ventas del día D contra el promedio diario del mes. Si el día D tiene menos de la mitad, muestra una advertencia: *"El día D tiene pocas ventas cargadas; si la carga está incompleta, corré con `--hasta D-1`"*.

## 3. Universo de datos

Decisión del 13/11/2026: **solo cuentan las ventas con todas las columnas numéricas completas**, salvo el número de cliente, que no participa de la contabilidad. Las columnas numéricas son las de `COLUMNAS_NUMERICAS` en `ingest.py`.

- Las filas incompletas **no entran en las métricas**, pero sí en el bloque de limpieza, que dice cuántas son y cuáles.
- La cabecera declara: *"N ventas analizadas · M excluidas por datos incompletos"*.

## 4. Bloques

### B1 · Avance del mes

| Dato | Ejemplo |
|---|---|
| Día de corte | 14 de 31 |
| Avance del mes | 45,2% |
| Ventas completas / excluidas | 312 / 9 |
| Advertencia de último día incompleto | si corresponde |

### B2 · A igual día

Del día 1 al D del mes actual contra el día 1 al D del mes anterior. Si el mes anterior es más corto, se toma hasta su último día.

| Métrica | Mes actual (1–D) | Mes anterior (1–D) | Variación |
|---|---|---|---|
| Ventas | | | % |
| Ticket promedio | | | % |
| Facturación | | | % |
| Ganancia neta | | | % |
| Margen neto | | | pp |

Mismas fórmulas que el informe: margen ponderado, base fiscal por régimen y recálculo.

### B3 · Proyección al cierre

**Supuesto declarado (decisión del 13/11/2026): proyección lineal.** El resto del mes sigue al ritmo diario promedio de los días 1 a D.

- **Proyección:** `acumulado / D × días del mes`, para ventas, facturación y ganancia neta. El margen y el ticket no se proyectan: se muestran los actuales.
- **Para igualar el mes anterior:** el ritmo diario que hace falta en los días que quedan, contra el ritmo actual.
- **Para superarlo:** lo mismo, con una meta del mes anterior + X% (ver §8).

| | Ritmo diario actual | Para igualar | Para superar (+X%) |
|---|---|---|---|
| Facturación | | | |
| Ganancia neta | | | |
| Ventas | | | |

### B4 · Qué acelera y qué frena

Para cada **plataforma, categoría y proveedor** con al menos 5% de participación en alguno de los dos tramos (el mismo umbral de relevancia del informe):

- Facturación a igual día contra el mes anterior, en % y en pesos.
- **Aporte a la variación total:** cuántos pesos de la diferencia del canal explica cada uno.
- Variación del margen, en pp.

Se muestran **los 3 que más aceleran y los 3 que más frenan** por aporte, y la tabla completa se puede desplegar.

### B5 · Limpieza de datos y anexo de filas a arreglar

- **Resumen por regla:** las reglas R01–R17 corridas sobre **todas** las filas del mes, incluidas las incompletas, con la cantidad de filas de cada una y su severidad.
- **Anexo:** la misma tabla que el informe (fila de la planilla, fecha, ID Order, número de cliente, cliente, producto y qué revisar), pero **con buscador y filtros por regla y severidad**, para ir reparando de a una.

## 5. Gráficos

Los que se definieron el 13/11/2026 para el monitor, más uno de avance:

| Gráfico | Qué muestra |
|---|---|
| **Acumulado diario** | Facturación acumulada día por día, del mes actual contra el anterior, con la proyección lineal punteada hasta fin de mes |
| **Participación de proveedores** | Burbujas: eje X facturación, eje Y margen, tamaño de la burbuja según la ganancia |
| **Margen por plataforma** | Barras con una línea punteada del margen promedio del canal |
| **Facturación y ganancia por categoría** | Barras horizontales |
| **Top 10 productos** | Tabla ordenada por ganancia neta |

**Interactividad:** se puede pasar el mouse para ver los valores exactos, elegir el sub-canal (ambos, Canal Verde o Stock Verde) y buscar y filtrar en el anexo.

## 6. Salida

- **Un solo archivo HTML autocontenido:** `output/Preliminar_AAAA-MM_dDD.html`. Se abre con doble clic en el navegador, sin servidor y sin internet.
- Está en `output/`, que ya está en `.gitignore`. **Es interno: tiene nombres de clientes en el anexo.**
- **Tecnología propuesta: Plotly**, una librería de Python que genera gráficos interactivos y puede embeber todo en el HTML. Pesa unos 4 MB por archivo, a cambio de funcionar offline y de no escribir JavaScript a mano.

## 7. Invariantes

| # | Regla |
|---|---|
| P1 | Uso interno. No tiene modo público y nunca se commitea. |
| P2 | La cabecera declara la fecha de corte, el día del mes, las filas excluidas y el supuesto de proyección. |
| P3 | Mismas fórmulas que el informe: el preliminar no recalcula a su manera. Un test compara ambos sobre el mes completo. |
| P4 | La proyección se presenta siempre como estimación, nunca como resultado. |
| P5 | El preliminar no congela nada: no escribe snapshots. |

## 8. Decisiones (13/12/2026)

| # | Decisión |
|---|---|
| A1 | "Superar" el mes anterior es **+10%**, configurable en `config.py` (`META_SUPERAR_PCT`). |
| A2 | `--hasta` queda como opción manual, para cuando el último día está cargado a medias. |
| A3 | Los gráficos se hacen con **Plotly**: interactivos, offline y en Python. |
| A4 | La advertencia del último día salta por debajo de la **mitad** del promedio diario (`UMBRAL_DIA_INCOMPLETO`). |

## 9. Fuera de alcance

- **Alertas tempranas contra los pisos de margen** y **hipótesis para el cierre**. No se eligieron para esta versión; se pueden sumar después sin cambiar el diseño.
- **Proyección con estacionalidad** (curva intramensual del mes anterior). La lineal es más simple de explicar, y la estacionalidad puede ser una versión 2.
