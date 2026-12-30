# Analytical Green Contrast

**Motor de informes ejecutivos de ventas reproducibles.**

Toma la planilla de ventas de un canal de e-commerce multimarketplace y genera, en segundos, el informe ejecutivo mensual y su resumen para la reunión de gerencia. Los números se recalculan desde los insumos de la planilla en lugar de leerse de sus fórmulas, se validan antes de escribir una sola línea y quedan congelados para poder reconstruir cualquier mes ya publicado.

![Primera página del informe de muestra](docs/muestra/img/informe-1.png)

> Los informes de muestra están generados con **datos sintéticos** en **modo público**: los montos van en unidades base y los proveedores con pseudónimo. Ver [docs/muestra](docs/muestra).

---

## El problema

Durante seis meses armé a mano el informe mensual de ventas del canal de dropshipping que analizo. Cada mes repetía las mismas cuentas, y cada mes aparecían los mismos problemas:

- **Cifras que cambiaban después de publicadas.** La planilla se seguía cargando después del cierre: un mes presentado con 23,04% de margen terminó siendo 24,51%. La caída que se había informado venía casi entera de la carga de datos.
- **La misma métrica con dos valores** en documentos distintos, sin que ninguno dijera de dónde salía cada uno.
- **Errores silenciosos.** Un costo que la búsqueda no encontraba quedaba en $0,00, y la venta sumaba como ganancia casi todo su monto. Ninguna fórmula daba error.

Este motor existe para que esos tres problemas no puedan repetirse.

## Qué hace

```mermaid
flowchart LR
    A[Planilla .xlsx] --> B[ingest<br/>lee y normaliza]
    B --> C[validate<br/>17 reglas de calidad]
    B --> D[metrics<br/>recalcula márgenes]
    B --> S[snapshot<br/>congela el mes]
    D --> E[sections + modules<br/>arman el contenido]
    C --> E
    E --> F[report<br/>Informe .docx]
    E --> G[qa<br/>Resumen y QA .docx]
    F -.modo público.-> P[publico<br/>unidades base + pseudónimos<br/>+ verificación final]
    G -.modo público.-> P
```

Cada corrida produce **dos documentos**:

| Documento | Para quién | Qué tiene |
|---|---|---|
| **Informe ejecutivo** | Lectura completa | Resumen, KPIs, rendimiento por plataforma, categoría y proveedor, productos destacados, gráficos, módulos condicionales, seguimiento de recomendaciones y nota metodológica. Al final, un anexo interno con las filas de la planilla que hay que reparar. |
| **Resumen y QA** | La reunión con gerencia | Titular, 6 KPIs, lo que funcionó y lo que hay que corregir, 3 prioridades y las preguntas que probablemente aparezcan, con la respuesta apoyada en un dato. |

### Decisiones de diseño

- **Recalcular, no leer.** El motor recalcula la ganancia neta desde precio, comisión, costo, IVA, IIBB y envío. Si su resultado difiere de la columna de la planilla, eso también es un hallazgo.
- **Validar antes de escribir.** Hay 19 reglas, de R01 a R19. Las seis últimas no estaban en el diccionario de métricas: salieron de revisar datos reales. Con `--estricto`, el informe no se genera si hay hallazgos de severidad alta.
- **Congelar lo publicado.** `--publicar` guarda una foto del mes con su huella SHA-256. Cuando ese mes cambia después, el informe siguiente lo declara: los cambios menores van a la nota metodológica y los de 5% o más tienen sección propia.
- **Las secciones se ganan su lugar.** El núcleo sale siempre. Los módulos (fuga logística, evolución semanal, capacidad del equipo…) aparecen solo si se cumple su condición de entrada. Si un mes no tiene nada que decir sobre un tema, ese tema no ocupa espacio.
- **Solo se cuentan ventas con los datos contables completos.** Si falta la fecha, el régimen, el precio, el costo, el IVA, la comisión o el envío, la venta queda afuera y el informe dice cuántas son y por cuánto. Si falta el cliente, el ID de orden o la categoría, se cuenta igual.
- **El resumen no calcula nada.** Todo dato del Resumen y QA existe en el informe completo, y un test lo verifica cifra por cifra.
- **El texto lo termina el analista.** El motor escribe frases plantilla con los números y deja marcas `[Completar: …]` donde hace falta interpretación. No inventa explicaciones.

## Uso

### Instalación

```bash
git clone https://github.com/AlinMer25/analytical-green-contrast.git
cd analytical-green-contrast
python -m venv .venv
source .venv/Scripts/activate      # Windows (Git Bash). En Linux/Mac: .venv/bin/activate
pip install -r requirements.txt
```

Requiere Python 3.10 o superior.

### Probarlo con datos sintéticos

```bash
python -m src.sample_data          # genera data/sample/ventas_sinteticas.xlsx
python -m src.report --archivo data/sample/ventas_sinteticas.xlsx --mes 2026-09
```

Los dos .docx quedan en `output/`.

### Con una planilla real

```bash
python -m src.report --archivo data/raw/ventas.xlsx --mes 2026-10 --corte bimestral
```

| Parámetro | Para qué |
|---|---|
| `--mes AAAA-MM` | Período a informar (obligatorio) |
| `--corte` | `mensual`, `bimestral`, `trimestral`, `cuatrimestral`, `semestral` o `anual`. Define la analítica larga. |
| `--canal` | `ambos`, `canal_verde` o `stock_verde` |
| `--estricto` | No genera si hay hallazgos de severidad alta |
| `--publicar` | Congela el mes como versión publicada |
| `--modo publico` | Montos en unidades base y proveedores con pseudónimo, verificado sobre el archivo final |
| `--factor` / `--factor-justificacion` | Activa la sección del factor del mes (la justificación es obligatoria) |
| `--dotacion "2026-09=2,2026-10=3"` | Activa la sección de capacidad y productividad |
| `--carga` / `--carga-justificacion` | Activa la sección de carga del período siguiente |

### Análisis preliminar del mes

Durante el mes, antes del cierre, para ver la tendencia y reparar datos con tiempo:

```bash
python -m src.preliminar --archivo data/raw/ventas.xlsx
```

Genera una página HTML interactiva en `output/`: avance del mes, comparación a igual día contra el mes anterior, proyección al cierre con el ritmo necesario para igualar o superar, facturación y ganancia por semana, qué plataformas, categorías y proveedores aceleran o frenan, y el anexo de filas a reparar con buscador. Toma por defecto la última fecha con ventas cargadas; `--hasta DD` fuerza otro día.

La proyección compite entre dos métodos (ritmo lineal y curva semanal aprendida de los meses cerrados). Un backtest mide cuánto se equivocó cada uno y se usa el mejor; `--metodo` permite forzarlo. Cada proyección queda registrada y se compara con el cierre real. Es de uso interno. Ver el [spec](docs/05-spec-analisis-preliminar.md).

### Recomendaciones con seguimiento

Las recomendaciones de cada mes se escriben en `data/recomendaciones/AAAA-MM.json`. El informe de ese mes las publica con un ID, y el del mes siguiente las retoma una por una: si la recomendación dice qué medir, el motor busca el dato y propone el estado (cumplida, en curso o no abordada).

```json
[
  {
    "id": "2026-10-01",
    "texto": "Corregir el precio en la plataforma con fuga logística",
    "medir": {"dimension": "Plataforma", "valor": "Macro Env. Gratis",
              "metrica": "margen_neto", "objetivo": 26.0}
  }
]
```

### Implementación asistida con IA

En [docs/prompts](docs/prompts) hay 8 prompts listos para usar con cualquier asistente de IA: diagnosticar si una planilla sirve para el motor, implementarlo paso a paso, adaptar la configuración, reparar los datos, completar el informe, redactar las recomendaciones, ensayar la reunión y resolver errores.

## Modo público y confidencialidad

El motor trabaja con datos comerciales reales, así que la confidencialidad está resuelta en el código y no depende de la buena voluntad de quien lo usa:

- Los datos reales, los snapshots, los informes generados, las recomendaciones y el mapa de pseudónimos **están en `.gitignore`**.
- En **modo público**, los montos se expresan en **unidades base**: 1 u. equivale al 1% de la facturación del mes base. Las proporciones se conservan y la magnitud no. Los márgenes, las variaciones y las participaciones son reales.
- Los proveedores reciben un **pseudónimo estable** con su rubro, por ejemplo "Proveedor B (tecnología)", que se mantiene igual entre informes.
- **Después de escribir el archivo, el motor lo vuelve a abrir** y busca montos en pesos y nombres reales. Si encuentra uno, borra el archivo y la generación falla.

La política completa está en [docs/04-politica-de-anonimizacion.md](docs/04-politica-de-anonimizacion.md).

## Límites de uso

- **La lógica es la de un negocio concreto.** El motor espera las columnas de una planilla específica y aplica su lógica fiscal: dos regímenes de facturación, IIBB del 4% sobre la base sin IVA, IVA del envío y comisión sobre el monto con IVA. No es una herramienta genérica de BI.
- **Los nombres de columna están fijos** en `src/config.py`. Otra planilla con otra estructura necesita adaptar ese archivo. La fase F7 propone un mapeo configurable para que eso no requiera tocar código.
- **Los umbrales son criterios de negocio, no verdades.** Los pisos de margen (23% y 20%), el 5% de relevancia y el 1 pp de brecha logística están declarados en `config.py` y documentados en el spec, justamente para que se puedan discutir.
- **El motor no reemplaza al analista.** Calcula, valida y señala. La interpretación, el porqué de cada número, sigue siendo trabajo humano, y el documento lo marca donde falta.

## Cómo está construido

```
src/
  config.py        nombres de columna, umbrales y rutas: todo lo que es criterio
  ingest.py        lectura de la planilla: fechas, números, errores de fórmula
  validate.py      reglas de calidad R01-R19 y anexo de filas a revisar
  metrics.py       recálculo de márgenes y agregaciones
  snapshot.py      congelado de datasets con huella SHA-256
  sections.py      secciones del núcleo, con frases plantilla
  modules.py       módulos condicionales y parámetros de ejecución
  seguimiento.py   recomendaciones con ID y su seguimiento
  charts.py        gráficos (en memoria, sin archivos intermedios)
  report.py        informe .docx y línea de comandos
  qa.py            Resumen y QA, derivado del informe
  semanas.py       las cuatro semanas del mes: un solo criterio para todo
  proyeccion.py    proyecciones que aprenden: métodos, backtest y registro
  preliminar.py    análisis preliminar del mes: cálculos y línea de comandos
  preliminar_html.py  la página HTML interactiva del preliminar
  publico.py       modo público y verificación final
  anonymize.py     índices y pseudónimos
  sample_data.py   2.295 ventas sintéticas con semilla fija
tests/             267 tests con pytest
docs/              inventario, spec del modelo, política de datos, apuntes de método
```

```bash
python -m pytest      # 267 passed
```

### Documentación

| Documento | Qué es |
|---|---|
| [01 · Inventario de secciones](docs/01-inventario-de-secciones.md) | Qué contenían los informes manuales, sección por sección, antes de escribir código |
| [02 · Spec del modelo](docs/02-spec-del-modelo.md) | El contrato del motor: secciones, parámetros, umbrales, invariantes y decisiones |
| [03 · Decisiones y lecciones](docs/03-decisiones-y-lecciones.md) | Por qué el motor es como es, y qué enseñaron los datos reales |
| [05 · Spec del análisis preliminar](docs/05-spec-analisis-preliminar.md) | El análisis de mitad de mes: igual día, proyección al cierre y limpieza de datos (F6) |
| [04 · Política de anonimización](docs/04-politica-de-anonimizacion.md) | Qué se publica, qué no y cómo |
| [00 · Apuntes de método](docs/00-apuntes-de-metodo.md) | Lo que aprendí construyéndolo: git, datos, tests y diseño |
| [Prompts de implementación](docs/prompts) | 8 prompts para adaptar y usar el motor con asistencia de IA |

## Hoja de ruta

| Fase | Estado |
|---|---|
| F0 · Gobernanza de datos | ✔ |
| F1 · Inventario y spec | ✔ |
| F2 · Motor base | ✔ |
| F3 · Anonimización y datos sintéticos | ✔ |
| F4 · Generación del informe y del resumen | ✔ |
| F5 · Documentación y defensa | ✔ |
| F6 · Análisis preliminar del mes, con proyecciones que aprenden | ✔ |
| F7 · Mapeo configurable de columnas | pendiente |

## Autor

**Marcos Olmedo Wasmuth**, analista de e-commerce y marketplaces. [LinkedIn](https://www.linkedin.com/in/marcos-olmedo-wasmuth-a1093b191)

Licencia [MIT](LICENSE).