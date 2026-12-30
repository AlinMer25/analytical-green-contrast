# 05 · Spec del análisis preliminar del mes (F6)

**Versión 1.1 · F6.1 en borrador (30/12/2026) · v1.0 aprobada el 13/12/2026**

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
- **Estacionalidad anual** (que diciembre se comporte distinto de otros meses). Necesita al menos un año completo de historia: con datos desde abril de 2026 no hay un diciembre anterior del que aprender.
- **Modelos de pronóstico open source** (por ejemplo, Chronos-Bolt de Hugging Face). Quedan como **F6.2 opcional, después de F7**, para competir en el mismo backtest de §10.

---

## 10. F6.1 · Proyecciones que aprenden (borrador del 30/12/2026)

### Por qué

En diciembre, con el corte al día 15, la proyección lineal quedó por debajo de lo que el mes ya había vendido el día 29. Es lo que hace la lineal cuando la segunda mitad del mes vende más que la primera. La proyección tiene que aprender de los meses anteriores y medir cuánto se equivoca. **Sin IA: con los datos propios del canal y un método que se puede verificar.**

### Las semanas del mes

Todo F6.1 usa las mismas semanas que `mod.evolucion` del informe: **se cuentan desde el día 1 del mes, no de lunes a lunes.**

| Semana | Días |
|---|---|
| S1 | 1 a 7 |
| S2 | 8 a 14 |
| S3 | 15 a 21 |
| S4 | 22 a fin de mes (7 a 10 días, según el mes) |

### 10.1 · Gráfico semanal

En el preliminar y en el informe ejecutivo, un **gráfico de barras con un par por semana: facturación y ganancia neta**.
- En el **informe**: las cuatro semanas del mes cerrado.
- En el **preliminar**: las semanas que ya pasaron en color pleno, la semana en curso con lo cargado hasta el día de corte, y las que faltan **proyectadas** en color claro.

Es exactamente el orden de datos del que aprende la curva semanal (§10.3).

### 10.2 · Registro de proyecciones

Cada corrida del preliminar agrega una fila a `output/proyecciones/registro.csv`, que está en `.gitignore` porque tiene cifras reales:

| Columna | Ejemplo |
|---|---|
| generado | 2026-12-15 |
| periodo · dia_corte · canal · metodo | 2026-12 · 15 · ambos · semanal |
| facturación, ganancia y ventas proyectadas | |
| proyección por semana (S1–S4) | |

Cuando el mes cierra, cada proyección registrada se compara con el resultado real:
- **En el preliminar del mes siguiente:** la sección "Cómo le fue a las proyecciones de {mes anterior}".
- **En el informe ejecutivo del mes:** el módulo `mod.proyecciones`, que entra si hay proyecciones registradas de ese mes. Muestra cada proyección, su error y qué semana explicó la diferencia.

### 10.3 · Curva semanal

Para cada mes cerrado de la historia, el motor calcula **qué parte del total del mes se vendió en cada semana**, para facturación, ganancia neta y ventas. El **perfil del canal** es el promedio de esas partes.

**Proyección con la curva:**
1. Parte esperada al día de corte = las semanas completas del perfil + la fracción de días de la semana en curso.
2. Proyección = acumulado ÷ parte esperada.
3. Proyección por semana = proyección total × la parte de cada semana en el perfil.

**Ejemplo:** si históricamente el 45% de la facturación del mes ocurre antes del día 15, y al día 15 van $200 M, la curva proyecta $200 M ÷ 0,45 = $444 M. La lineal proyecta $200 M ÷ 15 × 31 = $413 M.

### 10.4 · Backtest

"Si hubiera proyectado así en el pasado, ¿cuánto me habría equivocado?"

- Para cada mes cerrado y para cada corte (días 7, 14, 21 y 28), el motor proyecta **usando solo los meses anteriores a ese mes**, sin mirar el futuro, y compara contra el cierre real.
- Lo hace con los dos métodos: lineal y curva semanal.
- El resultado es el **error promedio de cada método, por corte**, y se muestra en el preliminar como "Precisión histórica".

### 10.5 · Qué método se usa

`--metodo auto` (por defecto) usa el método con menor error en el backtest para el corte más cercano al día de corte actual. También se puede forzar con `lineal` o `semanal`. La página dice siempre **qué método se usó, por qué, y su error histórico**. El invariante P4 se mantiene: la proyección es una estimación.

### 10.6 · Invariantes nuevos

| # | Regla |
|---|---|
| P6 | El backtest nunca usa datos del mes que está proyectando, ni de meses posteriores. |
| P7 | El registro de proyecciones solo se agrega: nunca se edita ni se borra una proyección ya hecha. |
| P8 | Con menos de 2 meses cerrados de historia, la curva semanal no se usa y se avisa por qué. |

### 10.7 · Decisiones para aprobar

| # | Pregunta | Propuesta |
|---|---|---|
| B1 | ¿La S4 va del 22 a fin de mes, o se suma una S5 con los días 29 a 31? | **S4 del 22 a fin de mes**, igual que el informe. Una S5 de 0 a 3 días daría un perfil inestable. |
| B2 | ¿El perfil usa todos los meses cerrados o los últimos N? | **Todos los meses cerrados.** Hoy hay ocho; cuando haya más de 12, se pasa a los últimos 12. |
| B3 | ¿El backtest mide facturación, ganancia y ventas? | **Sí, las tres**, y el método se elige por **facturación**. |
| B4 | ¿El gráfico semanal del informe va en Indicadores clave o en `mod.evolucion`? | **En Indicadores clave**, siempre. `mod.evolucion` sigue apareciendo solo cuando el mes no fue parejo. |
