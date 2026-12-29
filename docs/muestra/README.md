# Informes de muestra

La planilla y los dos informes usan un escenario ficticio. Sus resultados no
describen ventas, márgenes, proveedores ni participación de un comercio real.

```bash
python -m src.sample_data
python -m src.report --archivo data/sample/ventas_sinteticas.xlsx --mes 2026-09 \
  --modo publico --dotacion "2026-08=2,2026-09=3"
```

| Archivo | Qué es |
|---|---|
| [Informe ejecutivo](Informe_Ventas_2026-09_trimestral_publico.docx) | Informe completo |
| [Resumen y QA](Resumen_QA_2026-09_trimestral_publico.docx) | Síntesis para gerencia |
| [Indicadores](img/informe-1.png), [plataformas](img/informe-2.png) y [resumen](img/resumen-1.png) | Vistas previas de las tablas de los dos documentos |

Una unidad base representa el 1% de la facturación ficticia de abril de 2026.
Las marcas `[Completar: …]` son intencionales: el motor calcula los números,
y el analista redacta las explicaciones.
