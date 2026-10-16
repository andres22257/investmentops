# Revisión y pruebas de `sector-scan` sin mezclarlo con `portfolio`

## Propósito

Documentar qué revisar y cómo probar `sector-scan` después de la recomendación
de TLK, manteniendo el comando separado de `portfolio`. El objetivo es
determinar si `sector-scan` produce decisiones fundamentales y de entrada
confiables para su propio propósito: ampliar la exploración sectorial sin
rebajar el estándar de selección.

Este documento es una guía de diagnóstico y validación, no una autorización
para modificar la estrategia existente.

## Regla de aislamiento

`portfolio` y `sector-scan` son dos comandos distintos y deben seguir siéndolo:

- No cambiar pesos, umbrales, criterios de selección, universo, prompt ni flujo
  de decisión de `portfolio` para corregir un resultado de `sector-scan`.
- No hacer que `sector-scan` herede automáticamente la decisión, los pesos o
  los filtros de `portfolio`.
- No alimentar candidatos o resultados de un comando al otro como parte de
  sus decisiones normales.
- La comparación entre comandos es solo diagnóstica: se pueden mostrar sus
  resultados lado a lado sobre universos comparables, pero cada comando debe
  calcular su propio ranking y decisión.
- Si se necesita código compartido, demostrar primero que es neutral y
  compatible con ambos comandos; cubrirlo con pruebas de regresión de ambos.
  No usar este requisito como motivo para cambiar la estrategia de
  `portfolio`.
- Mantener pruebas, configuración, prompts e informes identificables por
  comando. Una falla en `sector-scan` no debe cambiar ni invalidar una decisión
  de `portfolio`.

## Contexto de la observación

El reporte examinado indica 294 tickers recibidos, 281 evaluados, 187
candidatos no excluidos y una compra confirmada por IA: TLK. TLK figura con
score absoluto 0.848, score relativo 100%, precio actual de $12.78 y entrada
P25 de $14.70. La IA justificó la compra con “FCF yield atractivo”, “margen
neto sólido” y “deuda moderada”, sin cifras para esas afirmaciones.

También aparece P/S 27.641,36 como contexto. El código actual contiene una
comprobación para omitir P/S extremos o inconsistentes con market cap e
ingresos. Hay que reproducir y rastrear esta discrepancia antes de concluir si
el reporte proviene de otra versión, otros datos o una ruta que evita la
validación.

Estos datos son señales para investigar, no una conclusión automática de que
TLK sea una mala empresa. Una puntuación relativa alta solo compara a TLK con
su grupo y no prueba por sí sola que sea una buena inversión.

## Superficies que revisar

### 1. Datos y normalización de fundamentales

- Trazar para TLK el origen y la fecha de ingresos, beneficio neto, FCF, deuda,
  capitalización, precio, moneda, P/S, beta y crecimiento.
- Comprobar si estados financieros y market data están normalizados a USD
  antes de derivar FCF yield, márgenes y múltiplos.
- Recalcular manualmente:
  - `FCF yield = free cash flow / market cap`;
  - `net margin = net income / revenue`;
  - `debt / revenue`;
  - `P/S = market cap / revenue`.
- Comparar los resultados calculados con las métricas consumidas por el score,
  el payload de IA y el informe.
- Confirmar que los datos faltantes, no finitos, de monedas incoherentes o
  múltiplos sospechosos bloquean o reducen la decisión según su importancia.
- Identificar si el informe corresponde al mismo commit/configuración del
  código actualmente revisado.

### 2. Score absoluto, comparables y decisión determinista

- Documentar exactamente qué métricas entran en calidad, valoración, riesgo y
  crecimiento para cada perfil sectorial.
- Verificar que una métrica no disponible no se convierta en una ventaja ni en
  un valor predeterminado favorable.
- Revisar si los topes de puntuación hacen que un FCF yield alto compense
  debilidades de calidad, deuda, crecimiento o estabilidad.
- Confirmar que el score absoluto mide un estándar propio y no solo combina
  unas pocas señales disponibles.
- Verificar que el score relativo se calcula únicamente con comparables
  razonables, en la misma moneda y con tamaño mínimo de grupo.
- Comprobar que el percentil relativo de 100% no habilita un `BUY` si la
  calidad absoluta o la evidencia son insuficientes.
- Revisar los criterios para `BUY`, `WATCH` y `EXCLUDED`, incluyendo alertas
  críticas y perfiles sin una valoración sectorial fiable.

### 3. Compuertas de precio y verificación de IA

- Confirmar que un `BUY` exige precio, P25, percentil, observaciones y
  confianza histórica válidos y coherentes.
- Verificar que la IA solo recibe candidatos previamente elegibles y no puede
  convertir `WATCH` o `EXCLUDED` en `BUY`.
- Revisar qué afirmaciones de la IA se validan contra datos reales. En
  particular, determinar cómo se verifican “FCF yield atractivo”, margen neto,
  deuda, beta, valoración razonable y riesgo cuando no se citan cifras.
- Comprobar que el BUY queda rechazado si la IA inventa o contradice cifras,
  métricas, moneda, valoración permitida o precio de entrada.
- El informe debe distinguir con claridad la clasificación determinista, la
  decisión de IA y la decisión final. “Confirmado por IA” no debe insinuar que
  se validaron afirmaciones que el código no comprueba.

### 4. Informe de salida

- Hacer que el informe permita reconstruir por qué un candidato quedó en
  `BUY`, `WATCH` o `EXCLUDED`.
- Mostrar score absoluto y relativo, grupo comparable, métricas usadas,
  métricas ausentes, advertencias, exclusiones y evidencia de precio.
- Mostrar las cifras cuantitativas que sustentan el resumen de IA o marcar
  explícitamente que una justificación cualitativa no fue validada.
- Investigar cualquier diferencia entre cifras de entrada, tablas y
  justificación de IA, incluyendo el P/S de TLK.
- Asegurar que, si ningún candidato es elegible, la salida indica
  `NO HAY CANDIDATOS ELEGIBLES` y no presenta el mejor candidato como
  recomendación implícita.

## Matriz de pruebas

### Pruebas unitarias deterministas de `sector-scan`

Usar datos sintéticos y proveedores simulados; estas pruebas no deben invocar
`portfolio` ni depender de cotizaciones en vivo.

- Pérdidas o ausencia de beneficio: no usar P/E como señal de baratura.
- FCF negativo, cero, faltante o yield extremo: bloquear o tratar
  conservadoramente la valoración.
- P/S extremo o incompatible con market cap/ingresos: no usarlo como evidencia
  y reportar la anomalía.
- Monedas distintas o conversión fallida: no comparar ni calcular ratios como
  si fueran homogéneos.
- Valores `NaN`, infinitos, cero y negativos: no generar puntuaciones o
  recomendaciones favorables.
- Datos esenciales faltantes: excluir o limitar a `WATCH`, nunca `BUY`.
- Riesgo crítico, deuda elevada o beta extrema: comprobar la clasificación y
  el motivo de exclusión.
- Percentil relativo alto con score absoluto bajo: no elegible para `BUY`.
- Grupo comparable pequeño, sector/industria desconocidos o moneda distinta:
  no asignar un percentil relativo engañoso.
- Sector cíclico: P/E bajo aislado no debe producir compra.
- `BUY` determinista fuera de zona de entrada o con historial insuficiente:
  degradar a `WATCH`.
- IA con afirmaciones numéricas inventadas o no respaldadas: rechazar BUY.
- IA que emite `BUY` global aunque no haya BUY por ticker validado: resultado
  final sin compras.
- Universo vacío, duplicados económicos y sectores desconocidos: salida
  estable y explicable.

### Pruebas de integración del comando

- Confirmar importación y reconocimiento de `sector-scan` por el CLI.
- Probar universo de archivo pequeño y controlado con proveedores simulados.
- Confirmar que el reporte refleja exactamente los datos usados en el cálculo.
- Probar el camino con IA habilitada y deshabilitada/no disponible.
- Confirmar que fallas de proveedores o IA se hacen visibles y no se presentan
  como una aprobación exitosa.
- Probar `--compare-portfolio` solo como comparación informativa, verificando
  que las decisiones individuales no se alteran ni se pasan de un flujo al
  otro.

### Pruebas de no regresión de `portfolio`

- Ejecutar las pruebas focalizadas existentes de portfolio después de cambios
  en componentes compartidos o el CLI:

  ```powershell
  python -m pytest investmentops/tests/test_portfolio_sector_bias.py investmentops/tests/test_portfolio_recommendation.py -q --tb=short
  ```

- Ejecutar el conjunto de pruebas de `sector-scan`:

  ```powershell
  python -m pytest investmentops/tests/test_sector_scan.py -q --tb=short
  ```

- Una prueba que ejercite `portfolio` debe verificar que una ejecución o
  configuración de `sector-scan` no altera su payload, ranking, decisión ni
  prompt. Usar dependencias simuladas y datos deterministas; no comparar
  recomendaciones exactas obtenidas de proveedores en vivo.
- No cambiar umbrales de `portfolio` para hacer pasar estas pruebas. Si una
  regresión aparece, corregir el aislamiento que la causó.

## Ejecución controlada y comparación

1. Guardar commit, configuración no sensible, universo exacto, opciones CLI,
   fecha/hora, proveedores y reporte generado. No guardar secretos.
2. Empezar con pocos tickers conocidos de sectores distintos y reproducir
   primero el caso de TLK.
3. Revisar datos y ratios antes de interpretar scores o respuestas de IA.
4. Ejecutar las pruebas deterministas antes de pruebas con proveedores reales.
5. Comparar `sector-scan` y `portfolio` únicamente con reportes separados y un
   universo comparable. No hacer que uno use el shortlist o el ranking del
   otro.
6. Registrar para cada comando su propio top, métricas, faltantes y decisión.
   La diferencia entre recomendaciones es una observación para investigar, no
   una instrucción para igualar los resultados.
7. Aceptar una compra solo si satisface las reglas independientes de
   `sector-scan`, su evidencia es reproducible y la IA no añade afirmaciones
   sin soporte.

## Criterios de aceptación

- La recomendación de TLK se puede reconstruir desde datos y reglas
  deterministas, o queda degradada/rechazada por evidencia insuficiente.
- No hay discrepancias sin explicar entre ratios calculados, payload de IA y
  reporte.
- Una puntuación relativa alta nunca sustituye la calidad absoluta, una
  valoración sectorial adecuada ni una tesis verificable.
- La IA no puede aprobar afirmaciones materiales sin respaldo cuantitativo ni
  cambiar una clasificación no elegible.
- La ausencia de candidatos elegibles produce cero compras explícitas, no una
  recomendación de relleno.
- Las pruebas focalizadas de `sector-scan` y de no regresión de `portfolio`
  pasan.
- `portfolio` permanece sin cambios de pesos, filtros, prompt, shortlist o
  decisión como parte de esta revisión.

## Orden sugerido de trabajo

1. Reproducir y explicar TLK y la discrepancia de P/S sin editar código.
2. Identificar las causas en el score, la decisión determinista, la compuerta
   de precio y la validación de IA.
3. Proponer cambios aislados para `sector-scan` y tests que reproduzcan cada
   fallo.
4. Implementar una sola corrección coherente por fase y ejecutar primero sus
   pruebas focalizadas.
5. Ejecutar pruebas de no regresión de `portfolio`; detenerse si requieren
   modificar su estrategia o si aparece una regresión.
6. Revisar el reporte de una nueva prueba controlada y esperar aprobación antes
   de cualquier integración entre comandos.

## Archivos de referencia

- [Plan incremental de `sector-scan`](./PLAN_SECTOR_SCAN_INCREMENTAL.md)
- [Reporte observado de `sector-scan`](./reports/sector_scan_report.md)
- [Implementación de `sector-scan`](./investmentops/sector_scan.py)
- [Prompt de `sector-scan`](./prompts/sector_scan.md)
- [Prompt de `portfolio`, solo como referencia comparativa](./prompts/portfolio.md)
