# Especificación del modelo de informe

Fase F1 · Contrato funcional, versión pública
Versión 1.5 — 13 de noviembre de 2026
Base empírica: `docs/01-inventario-de-secciones.md`

---

## 1. Propósito

Este documento define **qué produce el motor de informes y bajo qué
condiciones**. No describe implementación. Es el contrato que el código de F2
a F4 debe cumplir, y el documento contra el cual se verifica si lo cumple.

Toda regla acá declarada se deriva del inventario de siete informes reales. Las
decisiones que el inventario no podía resolver —umbrales, pisos, ventanas de
comparación— están marcadas como **[DECISIÓN]** con su justificación, para que
se puedan discutir y cambiar sin leer el código.

### El problema que resuelve

El motor resuelve tres problemas: módulos que entran o salen sin motivo
declarado, reexpresiones de cierres que no quedan registradas y cortes
comparativos que cambian la conclusión sin dejar explícita su ventana.

---

## 2. Artefactos de salida

El motor produce **dos documentos** por ejecución.

| ID | Documento | Destinatario | Relación |
|---|---|---|---|
| `A1` | Informe ejecutivo de ventas | Archivo del canal, consulta | Fuente |
| `A2` | Resumen y QA | Jefe de área, reunión mensual | **Derivado de A1** |

**Formato de salida: `.docx` para ambos.** Se genera directamente con
`python-docx` y admite edición antes de una reunión.

**Regla de derivación.** `A2` se compone a partir de `A1`. Todo dato que
aparece en `A2` debe existir en `A1`.

**Verificación asociada:** test que confirma que todo valor numérico de `A2`
tiene origen en `A1`. Se implementa en F3.

---

## 3. Parámetros de ejecución

Lo que hoy se decide informe por informe, pasa a ser parámetro declarado.

| Parámetro | Valores | Default | Qué controla |
|---|---|---|---|
| `mes_objetivo` | AAAA-MM | — | Período principal del informe |
| `corte_comparativo` | `mensual` · `bimestral` · `trimestral` · `cuatrimestral` · `semestral` · `anual` | `trimestral` | Qué sección de evolución se emite |
| `ventana_capacidad` | par de meses | últimos 2 | Base de la comparación de productividad |
| `piso_margen_alarma_1` | % | `23,0` | Primer umbral: callout de atención |
| `piso_margen_alarma_2` | % | `20,0` | Segundo umbral: alerta severa |
| `piso_margen_objetivo` | % | `26,0` | Nivel de recuperación declarado |
| `alarma_por_tendencia` | n.º de meses | `3` | Dispara por caída sostenida, sin importar el nivel |
| `canal` | `ambos` · `canal_verde` · `stock_verde` | `ambos` | Sub-canal incluido en el cálculo |
| `modo_publicacion` | `interno` · `publico` | `interno` | Activa la anonimización |

**Por qué declarar los parámetros.** Distintos cortes o ventanas pueden
dar conclusiones diferentes con la misma base: el resultado debe informar
cuál usó. El parámetro `canal` permite separar el catálogo sin inventario
del stock comprado. Los identificadores y valores del esquema se mantienen
por compatibilidad con la entrada del motor.

---

## 4. Modelo de composición

### 4.1 Identificadores estables

Las secciones se referencian por **ID**, nunca por número. El número de sección
se asigna al componer el documento, según qué módulos se activaron. Una
recomendación que dice "ver sección 7" se rompe en cuanto cambia la
composición; `mod.logistica` no.

### 4.2 Tipos de sección

| Tipo | Comportamiento |
|---|---|
| **Núcleo** | Se emite siempre. Sin condición |
| **Módulo** | Se emite si cumple su condición de entrada |

### 4.3 La regla de salida

> **Todo módulo que se emitió en el período anterior y no entra en el actual
> emite una línea de cierre declarando el motivo.**

Motivos admitidos: `resuelto` · `bajo umbral` · `se dejó de medir` ·
`absorbido por <id>`.

Una línea de cierre explica por qué una señal ya no se muestra:

> *Logística de envíos: no se emite en este período. Motivo: bajo umbral.*

---

## 5. Catálogo de secciones — Informe ejecutivo (A1)

### 5.1 Núcleo

---

**`core.encabezado`**
Mes, rango de fechas, `corte_comparativo` declarado, destinatario, autoría.
*Invariante:* el corte comparativo aparece siempre, explícito.

---

**`core.titular`**
Callout de apertura. El mes en 2-3 frases: resultado, contexto que lo explica,
alerta principal.
*Origen:* adoptado en julio, presente en los cinco informes siguientes.
*Invariante:* contiene al menos una cifra y al menos una alerta. Un titular
que solo celebra es un defecto.

---

**`core.resumen`**
3-4 párrafos. Estructura relevada, constante en los siete informes:
1. Resultado del período con variación
2. Causa principal del resultado
3. Motor de rentabilidad (qué sostuvo el mes)
4. Contracara (qué se deterioró)

*Invariante:* el párrafo 4 es obligatorio. Si el motor no encuentra deterioro,
lo declara explícitamente; no lo omite.

---

**`core.kpis`**
Grid de 6 a 9 indicadores con variación vs. período anterior.
*Mínimo obligatorio:* ventas, unidades, facturación, ganancia neta, margen
neto, ticket promedio.
*Invariante:* margen en puntos porcentuales (pp), nunca en %, para no
confundir "cayó 1,25 pp" con "cayó 1,25%".

---

**`core.plataformas`** · **`core.categorias`** · **`core.proveedores`**
Tres secciones separadas. Cada una: ranking por facturación, lectura de margen,
identificación de los extremos (mejor y peor rendimiento relativo).
*Origen:* fusionadas solo en junio v1; separadas en los seis informes
siguientes.
*Invariante:* cada sección reporta facturación **y** margen. Un ranking solo
por volumen oculta exactamente el fenómeno que el análisis de progreso
identificó como central.

---

**`core.productos`**
Top por ganancia neta + el producto de mejor margen del top.
*Invariante en `modo_publicacion = publico`:* nombre de producto sí, costo de
compra nunca.

---

**`core.comparativa`**
Tabla de 8-10 métricas contra el período anterior, con variación.
El período de comparación lo define `corte_comparativo`.
*Invariante:* incluye siempre ticket promedio junto a margen. Es el par que
distingue "vendimos más barato" de "vendimos con peor rentabilidad".

---

**`core.seguimiento`** — **sección nueva, no existía en el corpus**
Retoma las recomendaciones del período anterior y cierra cada una con dato.

Estados: `cumplida` · `en curso` · `no abordada` · `superada por los hechos`.

*Invariante:* se emiten **todas** las recomendaciones del período anterior,
incluidas las no abordadas. Si el agregado mejora, el motor también debe
señalar los componentes que contradigan esa lectura.

---

**`core.atencion`**
3 a 5 callouts. Cada uno: dato, causa identificada, consecuencia si no se
corrige.
*Invariante:* si se cruza cualquiera de los dos pisos de margen, o si se
cumple la condición de tendencia (§6), se emite obligatoriamente un callout de
margen, con la pérdida **expresada en pesos**.

---

**`core.recomendaciones`**
5 a 8 ítems en imperativo, cada uno con justificación numérica.
*Invariante:* cada recomendación recibe un ID persistente, para que
`core.seguimiento` pueda retomarla el período siguiente. Sin ID, el
seguimiento no es verificable.

---

**`core.metodologia`**
Volumen de datos, definición de márgenes, redondeo, y **toda reexpresión
aplicada** (ver §7).

---

### 5.2 Módulos

| ID | Título | Entrada | Tipo de umbral |
|---|---|---|---|
| `mod.integridad` | Nota de integridad de datos | Hubo depuración que altera cifras ya publicadas | Binario |
| `mod.factor_del_mes` | Factor del mes | Evento exógeno explica más que las métricas | **Cualitativo** |
| `mod.logistica` | Dónde se pierde margen | Hay al menos una plataforma o método con fuga real (§5.3) | **Numérico** |
| `mod.evolucion` | Evolución dentro del período | Dato semanal disponible y dispersión ≥ 1,5× entre semana pico y valle | **Numérico** |
| `mod.capacidad` | Capacidad y productividad operativa | Cambió la dotación, o se pidió la medición | Binario |
| `mod.evolucion_larga` | Analítica del corte largo | `corte_comparativo ≠ mensual` | Paramétrico |
| `mod.graduacion` | Canal Verde y Stock Verde | Hay filas de ambos sub-canales en el período | Binario |
| `mod.carga_siguiente` | Carga de trabajo del período siguiente | Carga entrante > capacidad medida | **Cualitativo** |

**[DECISIÓN 31/10/2026 — reemplaza el umbral anterior] `mod.logistica`.**

El umbral original era *balance de envíos ≥ 0,25% de la facturación*. **Se
descarta: mide el tamaño de la plataforma, no el problema.** Ver §5.3.

La condición de entrada pasa a ser: existe al menos una plataforma o método de
envío que cumpla simultáneamente las tres condiciones de **fuga real**:

| Condición | Valor |
|---|---|
| Balance de envíos negativo | < 0 |
| Margen por debajo de la referencia del canal | ≥ 1,0 pp |
| Participación en la facturación | ≥ 1,0% |

La tercera condición evita que una plataforma de tres operaciones encabece el
ranking por un margen extremo sobre una base irrelevante.

El módulo reporta, ordenado por **costo en pesos** y no por balance de envíos:
el margen de cada fila, su brecha contra la referencia, y cuánta ganancia se
habría obtenido operando al margen del canal.

**§5.3 — Por qué el balance de envíos no mide una fuga.**

Ejemplo ficticio: un marketplace tiene saldo de flete negativo pero margen
superior a la referencia porque cobra el envío dentro del precio. Otro,
con el mismo esquema comercial, tiene saldo negativo y también queda por
debajo del margen de referencia. Solo el segundo puede ser una fuga,
si además supera el umbral de participación.

- El **balance de envíos** dice que hubo un costo, no si se recuperó.
- El **margen** ayuda a saber si se recuperó, pero no explica por sí solo el motivo.

**[DECISIÓN] Umbral de `mod.evolucion` = dispersión ≥ 1,5×.**
El umbral evita dedicar una sección a un período sin diferencias semanales
relevantes.

**[DECISIÓN 31/10/2026] `mod.graduacion` — el mecanismo de graduación.**

El módulo reporta, para cada sub-canal: facturación, participación sobre el
total, margen neto y cantidad de operaciones. Más dos datos propios:

- **Los productos graduados en el período** — los que pasaron de Canal Verde a
  Stock Verde. Cada graduación deja rastro en la planilla, de modo que es un
  dato medido, no declarado.
- **El porcentaje del canal que no inmoviliza capital** — la participación de
  Canal Verde sobre el total.

El módulo distingue vender sin inmovilizar capital de comprar inventario.
Una diferencia de márgenes entre los dos modelos justifica investigar
causas (precio, mezcla de productos o tiempos de compra), no atribuirla
automáticamente al stock.

*Invariante:* el margen de cada sub-canal se reporta por separado. El margen
agregado solo no permite ver esta divergencia.

**Nota sobre los umbrales cualitativos.** `mod.factor_del_mes` y
`mod.carga_siguiente` no admiten umbral numérico: dependen de información que
no está en la planilla (una decisión de la empresa, una carga de trabajo
prevista). Se declaran como **entrada manual del analista**, y el spec exige
que, cuando se activan, el informe diga quién las activó y con qué
justificación. Un módulo cualitativo sin justificación declarada es
indistinguible de un módulo arbitrario.

---

## 6. El piso de margen

**[DECISIÓN 31/10/2026] Dos niveles de alarma, un objetivo, y una condición de
tendencia. La alerta siempre en pesos.**

| Nivel | Valor | Función |
|---|---|---|
| `piso_margen_alarma_1` | **23,0%** | Callout obligatorio en `core.atencion` |
| `piso_margen_alarma_2` | **20,0%** | Alerta severa: encabeza `core.atencion` y entra en las 3 prioridades de A2 |
| `piso_margen_objetivo` | **26,0%** | Nivel de recuperación declarado |
| `alarma_por_tendencia` | **3 meses** | Dispara con tres caídas consecutivas, cualquiera sea el nivel |

### 6.1 Nivel y tendencia

La alerta de nivel distingue un desvío de una caída severa. La de tendencia
se activa ante tres caídas consecutivas aunque no se cruce un piso.
Ejemplo ficticio: 28% → 27% → 26% → 25% activa la tendencia sin cruzar
ninguno de los pisos configurados.

### 6.2 Impacto monetario

Ejemplo ficticio: un punto porcentual sobre 100.000 equivale a 1.000;
sobre 500.000 equivale a 5.000. La diferencia en puntos no basta para
priorizar la pérdida.

> **Regla.** Todo callout de margen reporta la variación en pp, el costo
> monetario del período y la ganancia contrafáctica al margen anterior.

En `modo_publicacion = publico`, el impacto se expresa en unidades base
o como proporción, no en moneda original.

---

## 7. Reexpresión de períodos cerrados

El motor **puede** reexpresar meses ya publicados —depuración, cancelaciones,
carga tardía son motivos legítimos— pero no en silencio.

**Reglas:**

1. Toda serie histórica lleva versión. Un mes reexpresado conserva su valor
   anterior en el registro.
2. `core.metodologia` declara cada reexpresión aplicada en ese informe: métrica,
   valor anterior, valor nuevo, motivo.
3. Si la reexpresión supera el 5% en cualquier métrica de cabecera, se emite
   `mod.integridad` como sección propia.

Así, dos cierres con cifras distintas pueden leerse en paralelo sin
confundir una revisión válida con un error de cálculo.

---

## 8. Catálogo de secciones — Resumen y QA (A2)

| ID | Sección | Tipo | Nota |
|---|---|---|---|
| `qa.titular` | El titular del período | Núcleo | Deriva de `core.titular` |
| `qa.kpis` | Grid de 6 KPIs | Núcleo | Subconjunto de `core.kpis` |
| `qa.balance` | Lo que funcionó / Lo que hay que corregir | Núcleo | 5 bullets por columna |
| `qa.periodo` | El período en una línea | Núcleo | — |
| `qa.prioridades` | Las 3 prioridades | Núcleo | **Exactamente 3**, derivadas de `core.recomendaciones` |
| `qa.seguimiento` | Cierre del compromiso anterior | Núcleo | Deriva de `core.seguimiento` |
| `qa.productividad` | Dato de productividad del área | Módulo | Activo si `mod.capacidad` activo |
| `qa.preguntas` | Preguntas clave | Núcleo | 8 a 12, ver abajo |
| `qa.cierre` | Antes de entrar a la reunión | Núcleo | La historia en una línea |

### 8.1 Generación de `qa.preguntas`

Cada pregunta se deriva de un hecho del informe, no se inventa. Reglas de
generación relevadas del corpus:

| Condición en A1 | Pregunta obligatoria |
|---|---|
| Margen por debajo del piso | "¿Por qué bajó el margen?" |
| Ticket estable + margen en baja | "¿Vendimos más barato?" |
| Un proveedor > 40% de facturación | "¿No dependemos demasiado de X?" |
| Módulo cerrado este período | "¿Qué pasó con <tema del período anterior>?" |
| Crecimiento > 30% | "¿Esto se sostiene o fue puntual?" |
| Cambio de dotación | "¿El equipo rinde o se está estirando?" |

*Invariante:* toda respuesta propuesta contiene una cifra del informe. Una
respuesta sin dato es una opinión, y en una reunión se cae.

*Invariante de atribución:* cuando la respuesta atribuye un resultado al
trabajo del área, debe declarar primero lo que **no** es atribuible. El modelo
está en la P7 de septiembre: reconocer el aporte del precio, el catálogo y
Tecnología antes de aislar lo que solo explica la capacidad operativa. La
precisión en la atribución es lo que da autoridad; la sobreatribución es lo que
la destruye en la primera repregunta.

---

## 9. Invariantes globales

Se verifican por código en F3. Fallan el build, no advierten.

| # | Invariante | Alcance |
|---|---|---|
| I1 | Ningún valor monetario absoluto | `modo_publicacion = publico` |
| I2 | Todo dato de A2 existe en A1 | Siempre |
| I3 | Todo módulo emitido el período anterior y ausente ahora tiene línea de cierre | Siempre |
| I4 | Toda recomendación tiene ID persistente | Siempre |
| I5 | Toda reexpresión está declarada en `core.metodologia` | Siempre |
| I6 | Margen siempre en pp; variaciones monetarias siempre con su % sobre facturación | Siempre |
| I7 | Toda métrica usada existe en el diccionario de métricas | Siempre |

**Sobre I7.** El diccionario ya define 16 métricas con fórmula exacta y 12
reglas de validación, y establece su propia regla de oro: *ninguna métrica se
reporta si no está definida ahí primero*. El spec la adopta y la hace
verificable. F2 construye la capa de métricas sobre ese diccionario, no desde
cero.

---

## 10. Fuera de alcance

Declarado para que no se discuta después:

- **Generación de prosa narrativa.** El motor produce estructura, datos y
  alertas. La redacción de los párrafos de análisis queda en manos del
  analista. Automatizar el texto convertiría el proyecto en otra cosa.
- **Predicción o proyección.** El motor reporta lo que pasó.
- **Carga y limpieza del dato origen.** El motor consume una planilla ya
  depurada. Las reglas de validación del diccionario corren aguas arriba.
- **Distribución.** El motor produce archivos. Cómo llegan a destino no es su
  problema.

---

## 11. Registro de decisiones

| # | Decisión | Estado |
|---|---|---|
| D1 | Dos pisos de margen y una regla de tendencia | Parámetros explícitos en `config.py`; ajustar por contexto |
| D2 | Umbral de `mod.logistica` | **Reemplazada 31/10.** El 0,25% de facturación medía tamaño, no problema. Pasa al criterio de fuga real: balance negativo + brecha ≥ 1,0 pp + participación ≥ 1,0% |
| D3 | Formato de salida de A1 y A2: `.docx` | **Cerrada 31/10.** Generado con `python-docx` |
| D4 | Mes base del índice de anonimización: abril 2026 = 100 | **Cerrada.** Decidida 23/10, confirmada 31/10 |
| D5 | Cortes `cuatrimestral`, `semestral` y `anual`: sin precedente en el corpus | Declarados; se validan con el primer cierre que los use |
| D6 | Parámetro `canal` y `mod.graduacion` | **Cerrada 31/10.** El total (`ambos`) es la cifra correcta e histórica; el módulo aísla los dos modelos |
| D7 | Comparar el margen entre subcanales | Investigar causas antes de atribuir la diferencia al inventario |
| D8 | `Pago x Envío` puede duplicar el costo de envío | **Cerrada 31/10.** El envío se lee de `Diferencia Envío`, que es un hecho registrado. La versión recalculada queda solo para auditoría |
| D9 | Envío gratis: la política de incorporar el flete al precio no siempre lo cubre | **Abierta.** Revisar precios donde coincidan las señales de fuga |
| D10 | Uso del motor con planillas de otra estructura | **Cerrada 12/11.** Se hará por mapeo configurable (esquema canónico: el usuario declara cómo se llaman sus columnas y apaga lo que no aplica), como fase F6 posterior a F5. Se descarta el reconocimiento automático: si adivina mal, calcula con la columna equivocada sin fallar. Límite declarado: la lógica fiscal sigue siendo la del caso original, con partes apagables |
| D11 | Redacción de los párrafos del informe | **Cerrada 13/11.** El motor genera frases plantilla con los números del período (cifras calculadas para el período), que el analista edita y enriquece. La interpretación sigue siendo del analista |

---

*Marcos Olmedo Wasmuth — executive-report-engine · F1 · spec v1.5*
