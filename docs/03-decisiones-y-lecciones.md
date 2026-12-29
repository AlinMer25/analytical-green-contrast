# 03 · Decisiones y lecciones

Este documento cuenta **por qué** el motor es como es: qué problema resolvía, qué decisiones se tomaron y qué alternativas se descartaron, y qué enseñaron los datos reales cuando el código ya "funcionaba". Es la versión larga de las decisiones de diseño del [README](../README.md).

---

## 1. El punto de partida

El motor nació al automatizar un informe mensual de e-commerce. La versión pública documenta las decisiones, no los resultados comerciales del caso original.

Antes de escribir una línea de código, hice un **inventario de lo que contenían esos informes**, sección por sección ([01](01-inventario-de-secciones.md)), y una **especificación** con cada sección, cada umbral y cada decisión ([02](02-spec-del-modelo.md)). El inventario mostró problemas que no se veían de a un mes por vez:

| Problema | Ejemplo ilustrativo |
|---|---|
| Cifras que cambiaban después de publicadas | Ejemplo ficticio: un cierre con 18% de margen pasa a 21% al cargar ventas pendientes. |
| La misma métrica con dos valores | En un mismo mes convivieron dos cifras de productividad por operador, una con todas las categorías y otra sin Tecnología, sin aclararlo. |
| Secciones que desaparecían sin explicación | Una sección se retiraba un mes sin decir si el problema se había resuelto o solo había cambiado de lugar. |
| Errores silenciosos | Un costo que la búsqueda no encontraba quedaba en $0,00, y la venta sumaba como ganancia casi todo su monto. |

El objetivo pasó a ser que esos problemas **no pudieran repetirse**. No alcanzaba con hacerlos menos probables.

## 2. Decisiones de diseño

### Recalcular en lugar de leer

La planilla ya tiene una columna de ganancia neta, y leerla habría sido lo más fácil. El motor la **recalcula** desde precio, comisión, costo, IVA, IIBB y envío, con la bifurcación fiscal de cada régimen.

- **Por qué:** si el motor solo lee, hereda cualquier fórmula rota sin enterarse. Si recalcula, las diferencias con la columna de la planilla se convierten en un hallazgo.
- **Qué cuesta:** la lógica fiscal queda escrita en el código, y eso hace al motor específico de este negocio. Es el primer límite que declara el README.

### Validar antes de escribir

Hay 17 reglas de calidad (R01–R17), con severidad alta, media o baja. Los hallazgos aparecen en el informe, y con `--estricto` el informe no se genera si hay alguno de severidad alta.

- **Por qué:** un informe con un número mal calculado y bien presentado hace más daño que no tener informe.
- **Lo que pasó:** el diccionario de métricas original definía 13 reglas. Las cuatro últimas (R14 a R17) salieron de revisar los datos reales. La R17 la encontré revisando a mano el anexo de filas a revisar: un costo en $0,00 que ninguna regla marcaba.

### Congelar lo publicado

`--publicar` guarda una foto del mes, con su huella SHA-256. Cuando las cifras de un mes ya entregado cambian, el informe siguiente lo declara. Los cambios chicos van a la nota metodológica y los de 5% o más tienen sección propia.

- **Por qué:** la reexpresión no es un error. La planilla se sigue cargando después del cierre. El error es que pase sin que nadie lo diga.
- **Alternativa descartada:** bloquear la planilla al cierre. Era imposible, porque la carga tardía es parte de cómo trabaja el negocio.

### Las secciones se ganan su lugar

El informe tiene un **núcleo** que sale siempre y **módulos** que salen solo si se cumple su condición de entrada. La fuga logística aparece si alguna plataforma pierde margen por el flete; la evolución semanal, si el mes no fue parejo; la integridad de datos, si un mes publicado cambió.

- **Por qué:** un informe que muestra todo, todos los meses, entrena al lector a no leerlo.
- **Contrapartida:** cuando un módulo que estaba deja de aparecer, el resumen lo pregunta explícitamente ("¿Qué pasó con…?"). Que salga del informe no puede pasar en silencio.

### El resumen no calcula nada

El Resumen y QA para gerencia se arma **a partir de las secciones del informe completo**, sin recalcular. Un test extrae cada cifra del resumen (pesos, porcentajes, puntos) y comprueba que esté en el informe.

- **Por qué:** dos documentos que calculan por separado terminan diciendo cosas distintas. Es el problema de "la misma métrica con dos valores", resuelto por construcción.

### El texto lo termina el analista

El motor escribe frases plantilla con los números y deja marcas `[Completar: …]` donde hace falta interpretación.

- **Alternativa descartada:** generar la interpretación con un modelo de lenguaje dentro del motor. Habría producido explicaciones plausibles sin forma de verificarlas. Para eso hay [prompts separados](prompts/05-completar-el-informe.md) con reglas explícitas: no inventar cifras y separar hecho de hipótesis.

### Qué verifica el modo público

En **modo público**, los montos se expresan en unidades base (1 u. = 1% de la facturación del mes base) y los proveedores con pseudónimo. Después de escribir el archivo, el motor **lo vuelve a abrir**, busca montos en pesos y nombres reales y, si encuentra uno, borra el archivo y falla.

- **Límite:** la verificación no oculta proporciones ni garantiza que todo texto sea seguro para publicar. Por eso los ejemplos del repositorio se generan solo con datos ficticios.

## 3. Lo que enseñaron los datos reales

Los siguientes ejemplos reproducen mecanismos de error en entradas pequeñas,
sin incluir mediciones del negocio:

| Problema | Causa | Cobertura |
|---|---|---|
| Ventas asignadas a otro mes | Interpretar una fecha ISO con la regla de día primero | Probar ISO y `dd/mm/aaaa` |
| Factor de IVA inflado | Mezclar un número nativo `1.105` con texto `1,21` | Probar celdas nativas y texto localizado en la misma columna |
| Una pérdida mayor aparece como mejora | Dividir la variación por la base negativa | Comparar pérdidas consecutivas |
| Un encabezado no coincide | Espacio al final de un nombre de columna | Normalizar los encabezados antes de validar |

La lección: validar las formas de entrada que aparecen en producción y
contrastar el resultado con un cálculo de referencia. La demo demuestra el
funcionamiento, no revela el contraste con informes internos.

## 4. Lo que haría distinto

- **Datos sintéticos con la forma de los reales desde el principio:** fechas y números como celdas nativas, con alguna celda tipeada a mano. Habría encontrado los dos bugs más graves en F2 y no en F4.
- **La prueba contra un informe manual, antes.** Fue la validación más valiosa de todo el proyecto, y la hice al final.
- **La regla de duplicados (R11) es demasiado amplia.** Marca como duplicadas compras repetidas legítimas. Debería tener en cuenta el ID de orden.

## 5. Números del proyecto

| | |
|---|---|
| Fases cerradas | F0 a F4, entre el 27/10 y el 20/11/2026 |
| Módulos de código | 14 en `src/` |
| Reglas de calidad | 17 |
| Tests | 186 |
| Errores de tipos (Pyright) | 0 |
| Tiempo de generación de un informe | segundos |
