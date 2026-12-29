# Política de datos para el repositorio público

## Qué se publica

La planilla de `data/sample/`, los informes de muestra y los ejemplos
numéricos de la documentación emplean datos ficticios. El generador conserva
el esquema compatible con el motor, pero inventa los conteos, proporciones,
tickets, márgenes, nombres de plataformas y etiquetas de entrega. No se
calibra con la distribución de un comercio real.

## Qué hace el modo público

Un documento en `--modo publico` expresa montos en unidades base, usa
pseudónimos de proveedores y verifica después de la escritura si aparecen
montos en moneda o nombres de proveedores detectables. Los porcentajes,
conteos y proporciones siguen viniendo del insumo. No es un mecanismo de
anonimización integral ni una autorización para publicar datos reales.

## Qué queda fuera

No se publican planillas ni informes reales, datos de clientes, nombres
comerciales del caso, proveedores reales, costos, conjuntos de snapshots ni
métricas comerciales reales, aun cuando se transformen en índices. Los
insumos de trabajo y el mapa privado se separan mediante `.gitignore`; eso no
reemplaza revisar los cambios preparados y los archivos generados.

Antes de publicar una demo, regenerar todos los archivos visibles desde el
dataset ficticio y revisar las tablas, gráficos, imágenes y textos. Si hay
duda sobre el origen de un dato, no publicarlo.
