# Inventario de secciones — motor de informes de ventas

Fase F1 · Versión pública del relevamiento

## 1. Alcance y método

Se relevó qué secciones se repetían en los informes y cuáles solo aparecían
cuando había un motivo para incluirlas. La matriz conserva la estructura del
relevamiento, no los nombres de los archivos ni sus resultados comerciales.
El resumen para gerencia se analiza por separado en la sección 5.

## 2. La matriz

`●` presente como sección propia · `◐` presente pero fusionada o embebida en
otra · `○` ausente

| Sección | Jun | Jun·T | Jul | Ago | Sep·T | Sep·v2 | Sep·B | Frec. |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Encabezado y metadata de período | ● | ● | ● | ● | ● | ● | ● | 7/7 |
| Callout "El mes en una frase" | ○ | ○ | ● | ● | ● | ● | ● | 5/7 |
| Nota de integridad de datos | ○ | ● | ○ | ○ | ○ | ○ | ○ | 1/7 |
| **Resumen ejecutivo** | ● | ● | ● | ● | ● | ● | ● | **7/7** |
| **Indicadores clave (KPIs)** | ● | ● | ● | ● | ● | ● | ● | **7/7** |
| Factor del mes (evento exógeno) | ○ | ○ | ○ | ○ | ● | ● | ● | 3/7 |
| **Rendimiento por plataforma** | ● | ● | ● | ● | ● | ● | ● | **7/7** |
| Rendimiento por categoría | ◐ | ● | ● | ● | ● | ● | ● | 6/7 |
| Rendimiento por proveedor | ◐ | ● | ● | ● | ● | ● | ● | 6/7 |
| **Productos destacados** | ● | ● | ● | ● | ● | ● | ● | **7/7** |
| Análisis de logística de envíos | ◐ | ● | ● | ● | ○ | ○ | ○ | 4/7 |
| Evolución dentro del mes | ● | ● | ● | ● | ○ | ○ | ○ | 4/7 |
| Capacidad / productividad operativa | ○ | ○ | ○ | ○ | ● | ● | ● | 3/7 |
| Comparativa con período anterior | ◐ | ● | ● | ● | ● | ● | ● | 6/7 |
| Analítica trimestral | ○ | ● | ● | ● | ● | ● | ○ | 5/7 |
| **Puntos de atención** | ● | ● | ● | ● | ● | ● | ● | **7/7** |
| **Recomendaciones accionables** | ● | ● | ● | ● | ● | ● | ● | **7/7** |
| Carga de trabajo del mes siguiente | ○ | ○ | ○ | ○ | ○ | ● | ● | 2/7 |
| **Nota metodológica** | ● | ● | ● | ● | ● | ● | ● | **7/7** |

---

## 3. Núcleo fijo

Siete secciones aparecen en los siete informes, sin excepción. Son el
esqueleto del modelo y ninguna necesita disparador: se emiten siempre.

| Orden | Sección | Contenido invariante |
|---|---|---|
| 00 | Encabezado | Mes, rango de fechas, corte comparativo, destinatario, autoría |
| 01 | Resumen ejecutivo | 3-4 párrafos: resultado, causa, motor de rentabilidad, contracara |
| 02 | Indicadores clave | Grid de 6-9 KPIs con variación vs. período anterior |
| 03 | Rendimiento por plataforma | Ranking por facturación + lectura de margen |
| 04 | Productos destacados | Top por ganancia neta + el de mejor margen |
| 05 | Comparativa con período anterior | Tabla de 8-10 métricas con variación |
| 06 | Puntos de atención | 3-4 callouts, cada uno con dato, causa y consecuencia |
| 07 | Recomendaciones accionables | 6-7 ítems en imperativo, con justificación numérica |
| 08 | Nota metodológica | Volumen de datos, definición de márgenes, redondeo |

**Nota sobre el orden.** El núcleo no se emite en bloque: los módulos se
intercalan. La numeración definitiva del modelo debe ser por **identificador
estable** (`core.resumen`, `core.kpis`) y no por número correlativo, porque el
número de sección cambia según cuántos módulos se activen. Esta es la primera
decisión de diseño que el inventario obliga a tomar.

**Casi-núcleo (6/7).** *Rendimiento por categoría* y *Rendimiento por
proveedor* solo faltan como sección propia en el informe de junio v1, donde
estaban fusionadas en una sola ("Categorías y proveedores"). La separación en
junio trimestral fue una mejora que nunca se revirtió: desde entonces son dos
secciones en los seis informes siguientes. Van al núcleo.

---

## 4. Módulos opcionales y sus disparadores

Cada módulo aparece cuando algo lo justifica. El disparador se infiere de las
condiciones presentes en los meses donde aparece y ausentes donde no.

| Módulo | Meses | Disparador inferido |
|---|---|---|
| Analítica trimestral | Jun·T – Sep·T | Corte trimestral elegido para el informe |
| Logística de envíos | Jun·T – Ago | Balance de envíos materialmente negativo |
| Evolución dentro del mes | Jun – Ago | Hay dato semanal y una distribución con forma |
| Factor del mes | Sep (×3) | Evento exógeno que explica el resultado más que las métricas |
| Capacidad operativa | Sep (×3) | Cambio de dotación o medición de productividad disponible |
| Carga del mes siguiente | Sep·v2, Sep·B | Carga entrante excede lo medido como capacidad |
| Nota de integridad | Jun·T | Depuración de datos que altera cifras ya reportadas |
| Callout "mes en una frase" | Jul – Sep | Ninguno: se adoptó y se quedó |

### 4.1 El hallazgo del inventario: los módulos que se apagaron sin cerrar

Un balance de flete negativo no demuestra pérdida cuando el cliente ya pagó
el flete dentro del precio. Retirar una métrica que induce a error es
correcto; dejar de mostrarla sin explicar el motivo hace que el lector no
pueda distinguir la decisión de un olvido. Lo mismo pasa si un análisis
semanal se mueve a otro módulo sin avisar.

**Requisito:** declarar condiciones de entrada y salida. Si un módulo deja
de emitirse, indicar si se resolvió, bajó del umbral, se dejó de medir o
quedó absorbido por otra sección.

### 4.2 El mismo módulo con tres nombres

Ejemplo ficticio: una ventana muestra 90 → 92 operaciones por persona
(capacidad estable); otra, 65 → 92 (un aumento). Los dos titulares son
compatibles porque comparan períodos distintos. La ventana debe quedar
declarada, no elegida implícitamente por quien redacta.

---

## 5. El artefacto secundario: Resumen y QA para gerencia

Es un documento aparte, derivado del informe, con destinatario y función
propios. Estructura relevada sobre 5 ejemplares (jun, jul, ago, sep, sep·B):

| Sección | Frecuencia | Nota |
|---|---|---|
| Titular del mes | 5/5 | Núcleo |
| Grid de 6 KPIs | 5/5 | Núcleo. Subconjunto del grid del informe |
| Tabla "Lo que funcionó / Lo que hay que corregir" | 5/5 | Núcleo. 5 bullets por columna |
| El trimestre/bimestre en una línea | 5/5 | Núcleo |
| Las 3 prioridades | 5/5 | Núcleo. Siempre exactamente 3 |
| Dato de productividad del área | 1/5 | Módulo, espejo de la sección de capacidad |
| Seguimiento del compromiso anterior | 1/5 | Módulo. **Ver abajo** |
| Preguntas clave (P1…Pn) | 5/5 | Núcleo. 8 preguntas en jun-ago, 11 en sep |
| Antes de entrar a la reunión | 5/5 | Núcleo |

**El módulo que debería ser núcleo.** Un informe tiene que retomar los
compromisos anteriores, medir el resultado e indicar qué quedó pendiente.
Incluso si un grupo mejora en promedio, mostrar los casos que contradicen
esa conclusión evita recomendaciones engañosas.

---

## 6. Inconsistencias detectadas

### 6.1 Reexpresión silenciosa de meses cerrados

En un ejemplo ficticio, el cierre inicialmente registra 120 ventas y una
carga tardía lo lleva a 135. La reexpresión es válida: lo que falta es
declarar la versión, el valor anterior, el nuevo y el motivo.

### 6.2 Dos bases para la misma métrica

Una tabla puede contar solo parte del catálogo y otra el total. Ambas
pueden ser correctas, pero no deben presentar su resultado con el mismo
nombre si la base es distinta.

### 6.3 Categoría cargada con dos grafías

"Tecnologia" y "Tecnología" conviven en la planilla y parten la categoría en
dos al agregar. Se consolidó a mano en los informes de septiembre, lo cual
significa que **el número publicado no es reproducible desde el dato crudo**.
Está declarado en la nota metodológica, que es lo correcto, pero sigue siendo
una corrección manual sin registrar.

### 6.4 Tres cortes temporales para el mismo mes

Septiembre tiene informe trimestral, trimestral v2 y bimestral. Los tres son
del mismo mes con los mismos datos y llegan a titulares distintos. No es un
error: es la consecuencia de que el corte comparativo nunca fue un parámetro
declarado, sino una decisión tomada informe por informe.

---

## 7. Lo que el inventario le exige al modelo (entrada a F1)

1. **Identificadores estables de sección**, no numeración correlativa.
2. **Todo módulo declara condición de entrada y de salida.** Un módulo que
   deja de emitirse genera una línea que explica por qué.
3. **El corte comparativo es parámetro declarado** (mensual, bimestral,
   trimestral), no decisión implícita.
4. **La ventana de comparación de un módulo es parámetro**, no elección del
   redactor, cuando admite más de una.
5. **El seguimiento de recomendaciones del período anterior pasa a núcleo**,
   en el informe y en el resumen QA.
6. **Toda reexpresión de un mes cerrado se versiona y se declara** en el
   documento que la contiene.
7. **Una métrica, una definición, una base.** Si existen dos bases (total y
   base manual), son dos métricas con dos nombres.
8. **Ninguna corrección manual sin registro.** Lo que hoy se arregla a mano
   —la grafía de Tecnología— se corrige en el pipeline o se documenta como
   transformación.

Los puntos 7 y 8 conectan el inventario con el contrato de métricas y las
reglas de validación que usa el motor.

---

*Marcos Olmedo Wasmuth — executive-report-engine · F1*
