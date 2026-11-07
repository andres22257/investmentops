# Plan de mejora de `sector-scan`

## Objetivo

Hacer que `python -m investmentops sector-scan` encuentre y evalúe oportunidades en sectores que suelen quedar poco representados en `portfolio`, sin cambiar la estrategia ni el código de `portfolio`.

La cobertura sectorial debe ampliar la búsqueda, no garantizar una compra por sector. Si solo un candidato supera todos los filtros, se conserva una sola recomendación; si ninguno los supera, el reporte debe decir `NO HAY CANDIDATOS ELEGIBLES`.

Este plan complementa `PLAN_SECTOR_SCAN_INCREMENTAL.md`. No lo sustituye y no autoriza cambios en `portfolio`.

## Hipótesis inicial

El universo actual sí contiene varios sectores, pero parte de la fuente de mercado se construye mediante `resolve_portfolio_universe`. Después, sector-scan aplica un score absoluto común, con perfiles de valoración distintos y un orden global. Eso podría limitar la búsqueda de sectores menos representados y favorecer perfiles con métricas que puntúan más fácilmente, aunque el orden de entrada no determine el ranking cuando se analiza el universo completo.

La hipótesis se debe verificar en la Fase 0 con el reporte, la composición del universo y pruebas pequeñas. No asumir que un ticker tecnológico es incorrecto solo por su sector.

## Reglas de trabajo

- Ejecutar una fase por vez y detenerse al terminar para revisar los resultados.
- Leer el código actual antes de cada cambio; no confiar en conclusiones de sesiones anteriores.
- No modificar `portfolio`, sus pesos, umbrales, prompt ni ranking.
- Mantener `sector-scan` como comando y estrategia independientes.
- No forzar BUY para representar un sector ni rechazar un BUY solo por pertenecer a Tecnología, Finanzas o Materiales.
- No recomendar por tamaño, liquidez, popularidad, volumen, screener o cobertura sectorial aislados.
- No inventar ni mezclar métricas, monedas o comparables.
- No usar P/E con beneficios negativos o no válidos.
- P/S puede complementar la valoración, especialmente donde corresponda, pero no basta por sí solo para BUY. Cualquier cambio en su peso debe estar respaldado por una tesis y tests.
- Antes de cada edición de código, añadir o ajustar una prueba unitaria pequeña, determinista y sin red para el comportamiento esperado.
- Después de cada edición, ejecutar primero solo el test unitario focalizado. Si falla, corregir esa fase y repetirlo antes de continuar.
- Al cerrar una fase con código, ejecutar la suite focalizada de sector-scan y revisar `git diff --check`.
- No revertir cambios ajenos, no crear commits y no avanzar a otra fase sin revisión del usuario.

## Fase 0: línea base y flujo real

### Objetivo

Medir qué explora y recomienda hoy el comando, antes de cambiar lógica.

### Tareas

1. Revisar `git status --short` y preservar todos los cambios existentes.
2. Ejecutar `python -m pytest investmentops/tests/test_sector_scan.py -q --tb=short` y guardar el resultado.
3. Revisar el reporte actual: candidatos por sector, score, valoración utilizada, BUY/WATCH y motivos de degradación.
4. Seguir el flujo de `market`, `watchlist` y `file`: origen, deduplicación, límites, análisis, score, comparación relativa, gate de entrada y verificación IA.
5. Confirmar si la lista se limita antes de puntuar y si el orden de entrada cambia el conjunto analizado.
6. Medir la representación de Healthcare, Industrials, Utilities, Real Estate y otros sectores frente a Tecnología, Financial Services y Basic Materials.
7. Determinar con datos actuales por qué CRM supera los filtros, sin asumir que su sector lo invalida.

### Pruebas de esta fase

- Solo inspección y tests existentes; no editar código.
- Si el módulo de tests tiene una prueba focalizada relevante, ejecutar esa antes de toda la suite.

### Criterio de aceptación y parada

Entregar la línea base, una hipótesis verificable y el test más pequeño para refutarla. Detenerse; no empezar cambios.

## Fase 1: auditar métricas y calibración

### Objetivo

Identificar si las reglas actuales permiten comparar de forma justa empresas de industrias distintas.

### Tareas

1. Documentar los perfiles actuales y las métricas que realmente aportan al score.
2. Comprobar casos de beneficio negativo, FCF ausente/negativo, P/E ausente, P/S extremo, monedas y datos faltantes.
3. Revisar si el score absoluto común y el score relativo tienen referencias comparables entre sectores.
4. Evaluar cómo se tratan farmacéuticas, infraestructura operativa, Utilities y REITs. No clasificar todos esos negocios como un único tipo.
5. Separar fallos de datos, de universo, de valoración y de timing.
6. Proponer el cambio mínimo que respete el plan original. No cambiar P/E por P/S de forma automática.

### Pruebas de esta fase

- No editar código.
- Reutilizar pruebas existentes y diseñar los casos faltantes como fixtures locales, sin llamadas de red.

### Criterio de aceptación y parada

Presentar hallazgos con ejemplos del código, límites conocidos y propuesta mínima. Esperar revisión antes de diseñar implementación.

## Fase 2: diseño de cobertura del universo

### Objetivo

Aumentar la probabilidad de analizar sectores poco representados sin imponer recomendaciones.

### Diseño por definir

- Mantener la fuente amplia de mercado como una entrada posible, no como única vía.
- Evaluar fuentes o screeners sectoriales disponibles para ampliar Healthcare, Industrials, Utilities e infraestructura.
- Combinar candidatos y deduplicar empresas/clases antes de puntuar.
- Hacer que los límites, si se usan, sean explícitos y deterministas; no depender accidentalmente del orden del proveedor.
- Si un sector no aporta suficientes datos/candidatos, informarlo; no completar con tickers mediocres.
- Mantener `--universe file`, `watchlist` y los filtros de sector utilizables.

### Tests unitarios concisos

- El universo combina fuentes y deduplica una misma empresa.
- La permutación del orden de entrada no cambia el conjunto analizado cuando no hay límite.
- Un límite explícito tiene comportamiento determinista y respeta el límite por sector.
- Universo vacío, desconocido o de un solo sector continúa funcionando.

### Criterio de aceptación y parada

La fuente añade cobertura verificable de sectores objetivo sin cambiar la elegibilidad BUY. Implementar solo después de aprobación del diseño; validar cada cambio con su test unitario focalizado.

## Fase 3: diseño y calibración del score

### Objetivo

Evitar que la escala global favorezca estructuralmente a determinados perfiles por tener métricas distintas.

### Diseño por definir

- Mantener un score absoluto que mida mínimos de calidad, valoración y riesgo; no reemplazarlo por un percentil sectorial.
- Comparar candidatos con pares de la misma industria cuando haya suficientes observaciones; documentar el fallback sectorial y su menor confianza.
- Revisar la contribución global de crecimiento y valoración para que métricas con escalas diferentes no se comparen sin justificación.
- Definir qué evidencia válida permite valorar farmacéuticas e infraestructura según los datos realmente disponibles.
- Real Estate/REIT solo podrá habilitar valoración cuando exista una métrica apropiada y verificable, por ejemplo FFO/AFFO; no sustituirla por FCF/P/E.
- P/S nunca será la única razón para comprar. Si complementa la valoración, exigir también calidad/FCF, riesgo y datos suficientes.
- No alterar umbrales hasta contar con fixtures que ilustren el antes/después y eviten BUY falsos.

### Tests unitarios concisos

Crear casos deterministas para:

- Farmacéutica rentable con valoración y FCF válidos: puede alcanzar BUY si también supera score relativo, riesgo y timing.
- Farmacéutica sin beneficio ni FCF positivo: no puede alcanzar BUY.
- Candidato con P/S atractivo pero sin calidad/flujo de caja: no BUY.
- Infraestructura clasificada como Utilities/Industrials: se evalúa con métricas admitidas y datos suficientes.
- REIT sin FFO/AFFO válido: no BUY.
- Score relativo alto con score absoluto bajo: no BUY.
- Moneda incompatible, valores no finitos y métricas ausentes: bloqueo o WATCH según esencialidad.
- Tecnología no recibe rechazo automático por sector; CRM-like solo pasa si cumple todos los filtros.

### Criterio de aceptación y parada

Cada sector objetivo usa evidencia defendible, y ningún sector puede pasar por percentil relativo, cobertura o una métrica aislada. No implementar hasta revisar el diseño.

## Fase 4: separación entre exploración y recomendación

### Objetivo

Hacer visible el descubrimiento sectorial sin confundirlo con una orden de compra.

### Tareas

- Mantener la lista final BUY sometida a todos los gates existentes y a los gates que se aprueben.
- Añadir, si aporta claridad, una vista de mejores candidatos investigados por sector, separada de BUY/WATCH/EXCLUDED.
- Mostrar por candidato qué métrica habilitó la valoración, qué falta y qué filtro bloqueó la compra.
- Explicar la ausencia de BUY por sector sin declarar una oportunidad inexistente.
- No dejar que IA convierta WATCH en BUY ni que la cobertura sectorial influya en la confirmación.

### Tests unitarios concisos

- Un candidato destacado para exploración no aparece como BUY si falla un gate.
- Cero BUY muestra `NO HAY CANDIDATOS ELEGIBLES`.
- La vista por sector no cambia clasificación, score ni decisión.
- IA solo confirma candidatos determinísticamente elegibles y con evidencia.

### Criterio de aceptación y parada

El reporte distingue con claridad "interesante para investigar" de "elegible para comprar". Validar primero el test pequeño de reporte/clasificación.

## Fase 5: prueba controlada y revisión final

### Objetivo

Verificar el resultado con un universo pequeño antes de usar el universo completo.

### Procedimiento

1. Ejecutar las pruebas unitarias nuevas individualmente.
2. Ejecutar `python -m pytest investmentops/tests/test_sector_scan.py -q --tb=short`.
3. Ejecutar sector-scan con un archivo pequeño y reproducible que incluya Tecnología, Healthcare/farmacéutica, Industrials o Utilities y, si aplica, infraestructura/REIT.
4. Revisar métricas, clasificación, timing y motivos; no evaluar solo por el número de BUY.
5. Regenerar el reporte completo únicamente después de aprobar la prueba pequeña.
6. Confirmar que no hay cambios en `investmentops/core/orchestrator.py`, prompt/configuración de portfolio ni sus decisiones.
7. Ejecutar `git diff --check` y revisar los archivos modificados.

### Criterio de aceptación y parada

Sector-scan explora sectores diversos, reporta honestamente sus límites, no recomienda por cobertura aislada y puede devolver cero BUY. Entregar archivos cambiados, tests/resultados, ejemplo de uso y confirmación de que `portfolio` no se tocó. Detenerse para revisión.

## Prompt operativo

```text
Lee PLAN_MEJORA_SECTOR_SCAN.md y ejecuta únicamente la fase indicada. Si no se indica fase, empieza por Fase 0.

No edites durante fases de diagnóstico o diseño. Antes de cada cambio, inspecciona el código actual. Para cada edición, crea o ajusta un test unitario pequeño, determinista y sin red; ejecútalo inmediatamente. Si falla, corrige la fase actual y repite ese test antes de cualquier otra acción. No avances sin revisión del usuario.

No modifiques portfolio. No fuerces BUY para equilibrar sectores. No rechaces un candidato solo por su sector. No uses P/S como única señal ni P/E con beneficios negativos. No inventes datos sectoriales o financieros. Separa exploración de elegibilidad final.

Al terminar la fase, entrega: diagnóstico/cambios, archivos afectados, test focalizado y resultado, riesgos pendientes y criterio de continuación. Detente y espera revisión.
```
