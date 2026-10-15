# Plan incremental: exploracion sectorial sin alterar `portfolio`

## Objetivo

Crear, de forma gradual y reversible, un comando separado para explorar oportunidades en sectores menos representados por el comando actual:

```text
python -m investmentops sector-scan
```

El comando existente debe seguir siendo la referencia operativa:

```text
python -m investmentops portfolio
```

`portfolio` ha generado resultados rentables y no debe modificarse durante las primeras fases. El nuevo comando debe permitir comparar resultados sin poner en riesgo la estrategia actual.

## Reglas de trabajo

- Ejecutar una sola fase cada vez.
- Leer el código actual antes de editarlo.
- No deshacer cambios del usuario.
- No crear commits.
- No hacer refactorizaciones amplias.
- No cambiar pesos, umbrales ni decisiones de compra de `portfolio`.
- No modificar `portfolio` salvo que una fase posterior lo autorice explícitamente.
- Después de cada edición ejecutar primero el test más pequeño relacionado.
- Si un test falla, detenerse y corregir esa fase antes de continuar.
- Mostrar los resultados y esperar revisión antes de iniciar la siguiente fase.
- No inventar métricas cuando falten datos.
- No mezclar monedas.
- No usar P/E cuando los beneficios sean negativos o inexistentes.
- No comparar automáticamente deuda, P/B, márgenes o crecimiento de sectores estructuralmente distintos.
- La diversificación debe ampliar la búsqueda, no obligar a incluir empresas claramente peores.
- El nuevo comando debe ser tan estricto como `portfolio`, aunque use criterios adaptados a su objetivo.
- Tener liquidez, capitalización, volumen o dinero institucional NO es motivo suficiente para recomendar.
- Si ningún candidato supera todos los filtros mínimos, debe informar `NO HAY CANDIDATOS ELEGIBLES`.
- Es preferible devolver cero recomendaciones antes que rellenar el resultado con empresas mediocres.
- Todo candidato recomendado debe tener una tesis fundamental verificable, valoración razonable para su sector y riesgo aceptable.
- Los datos faltantes deben reducir la confianza o bloquear la recomendación cuando afecten a una métrica esencial.

## Fase 0: estado inicial y error actual

### Objetivo
Obtener una base verificable antes de modificar código.

### Tareas

1. Ejecutar y guardar la salida completa de:

   ```text
   python -m investmentops portfolio
   ```

2. Capturar el traceback completo del código de salida 1.
3. Revisar el estado del repositorio:

   ```text
   git status --short
   git diff -- investmentops/core/orchestrator.py investmentops/tests/test_portfolio_sector_bias.py
   ```

4. Ejecutar la prueba focalizada existente:

   ```text
   python -m pytest investmentops/tests/test_portfolio_sector_bias.py investmentops/tests/test_portfolio_recommendation.py -q --tb=short
   ```

5. Identificar el flujo actual de:
   - construcción del universo;
   - preanálisis;
   - crecimiento;
   - calidad;
   - valoración;
   - ranking;
   - shortlist enviado a la IA.

### Restricción
No editar archivos.

### Criterio de aceptación
El informe debe incluir el traceback, los tests iniciales, los archivos implicados y una hipótesis concreta sobre el sesgo sectorial.

### Punto de parada
Detenerse y presentar el diagnóstico. No iniciar la Fase 1 automáticamente.

## Fase 1: auditoría de valoración

### Objetivo
Determinar si los múltiplos globales explican la concentración sectorial.

### Tareas

1. Leer las funciones que calculan P/E, P/B, P/S, crecimiento, calidad y riesgo.
2. Comprobar qué ocurre cuando:
   - el beneficio es negativo;
   - no hay P/E;
   - el beneficio es excepcionalmente cíclico;
   - solo existe P/B;
   - solo existe P/S;
   - faltan datos financieros.
3. Determinar si cada métrica se compara globalmente o dentro de sector/industria.
4. Revisar posibles diferencias entre bancos, tecnología, energía, minería, salud, consumo e industriales.

### Restricción
No editar código.

### Entregable
Un diagnóstico con ejemplos del código y una propuesta mínima. No proponer todavía cambiar P/E sin explicar qué referencia sectorial fiable existe.

### Punto de parada
Detenerse para revisión.

## Fase 2: diseño del nuevo comando

### Objetivo
Definir una superficie pequeña y aislada para `sector-scan`.

### Diseño esperado

- Módulo separado, preferentemente `investmentops/sector_scan.py`.
- Subcomando CLI separado.
- Reutilización de proveedores, normalización, deduplicación y reportes existentes.
- Configuración opcional para sectores y límites.
- Salida con ticker, nombre, sector, industria, score absoluto, score relativo y datos faltantes.
- Resultado estricto: `BUY`, `WATCH` o `NO HAY CANDIDATOS ELEGIBLES`.
- Separación obligatoria entre candidatos investigados y candidatos realmente recomendables.

### El diseño debe responder

- Qué universo consulta.
- Cómo evita que un P/E bajo domine todo.
- Qué métricas usa por tipo de sector.
- Cómo trata pérdidas y datos faltantes.
- Cómo compara dentro de sector.
- Qué no reutiliza de `portfolio`.
- Qué condiciones bloquean una recomendación.
- Qué condiciones permiten únicamente `WATCH`.
- Qué evidencia mínima exige para emitir `BUY`.

### Restricción
No implementar aún.

### Punto de parada
Presentar el diseño y esperar revisión.

## Fase 3: esqueleto mínimo

### Objetivo
Crear un comando ejecutable que no cambie `portfolio`.

### Implementación

1. Registrar `sector-scan` en el CLI.
2. Aceptar un universo pequeño o una lista de tickers.
3. Obtener datos mediante componentes existentes.
4. Mostrar una salida mínima con sector e industria.
5. Generar un reporte básico.

### Tests obligatorios

- El comando se puede importar.
- El CLI reconoce `sector-scan`.
- Un universo vacío no falla.
- Un ticker con sector conocido se representa correctamente.

### Validación
Ejecutar primero los tests nuevos y después:

```text
python -m pytest investmentops/tests/test_portfolio_sector_bias.py investmentops/tests/test_portfolio_recommendation.py -q --tb=short
```

### Punto de parada
Detenerse si el comando original cambia o si falla cualquier test.

## Fase 4: métricas y ranking relativo

### Objetivo
Añadir una valoración prudente sin alterar `portfolio`.

### Política estricta de decisión

El nuevo comando no debe recomendar una empresa solo porque sea barata, líquida,
grande, popular o pertenezca a un sector que se quiera cubrir. La cobertura
sectorial sirve para buscar mejor, no para rebajar el estándar.

Una empresa solo puede clasificarse como `BUY` si cumple simultáneamente:

- datos financieros suficientes y consistentes;
- beneficio y/o flujo de caja válidos para su tipo de negocio;
- tesis de crecimiento o estabilidad comprensible;
- valoración razonable frente a su sector o industria;
- riesgo financiero aceptable;
- ausencia de una alerta crítica de precio, deuda, pérdidas o deterioro;
- score absoluto mínimo, no solo buen percentil relativo;
- score relativo competitivo dentro de su sector;
- confianza mínima basada en datos reales.

Si cumple parte de los criterios pero no todos, debe ser `WATCH`, nunca `BUY`.
Si faltan datos esenciales o existe una alerta crítica, debe quedar fuera.
Si no queda ningún candidato que supere los filtros, el reporte debe decir
explícitamente `NO HAY CANDIDATOS ELEGIBLES` y no fabricar un top sectorial.

### Reglas de métricas

- P/E solo si el beneficio es positivo.
- P/E no debe ser la única señal de valoración.
- P/B debe tener especial sentido en servicios financieros, pero no dominar sectores donde sea poco representativo.
- P/S puede complementar empresas de márgenes bajos o crecimiento, sin sustituir calidad y flujo de caja.
- No usar múltiplos negativos como si fueran baratos.
- No dar ventaja automática por dividendos.
- Separar score absoluto de score relativo dentro del sector.
- Informar qué métricas fueron usadas y cuáles faltaron.
- Advertir cuando la comparación sea débil.
- No convertir un percentil alto dentro de un sector débil en una recomendación.
- No permitir que un candidato pase por tener un score relativo alto si su score absoluto está por debajo del mínimo.
- No recomendar por liquidez, market cap, volumen, dividendos, screeners o dinero institucional de forma aislada.
- Mantener una lista separada de motivos de exclusión: pérdidas, deuda, valoración, datos insuficientes, deterioro o riesgo.

### Tests obligatorios

- Beneficio negativo: P/E no utilizado.
- P/E ausente: no se produce crash ni valoración falsa.
- Empresa con solo P/B.
- Empresa con solo P/S.
- Datos incompletos.
- Sectores con métricas diferentes.
- Comparación relativa dentro de un sector.
- Valores no finitos.
- Monedas distintas.
- Candidato barato pero con pérdidas: excluido.
- Candidato con score relativo alto pero score absoluto bajo: no elegible.
- Candidato líquido/popular sin tesis fundamental: no elegible.
- Todos los candidatos bajo el mínimo: salida `NO HAY CANDIDATOS ELEGIBLES`.
- Candidato parcialmente válido: `WATCH`, no `BUY`.

### Punto de parada
No continuar hasta que pasen los tests nuevos y la suite focalizada existente.

## Fase 5: cobertura sectorial

### Objetivo
Ampliar el universo explorado sin forzar la recomendación final.

### Sectores mínimos a evaluar

- Healthcare.
- Industrials.
- Consumer Cyclical.
- Consumer Defensive.
- Energy.
- Utilities.
- Real Estate.
- Communication Services.
- Basic Materials.
- Financial Services.
- Technology.

### Reglas

- Deduplicar empresas y clases de acciones.
- Mantener la conversión de monedas existente.
- Mantener límites de datos y tiempos de ejecución.
- Mostrar cuántos candidatos aporta cada sector.
- No rellenar artificialmente el top con empresas de baja calidad.

### Tests obligatorios

- Cobertura mínima de sectores.
- Universo de un solo sector.
- Universo vacío.
- Duplicados económicos.
- Sector desconocido.

## Fase 6: reporte y comparación

### Objetivo
Hacer visible por qué aparece cada candidato.

### El reporte debe mostrar

- Universo total.
- Candidatos por sector.
- Sector e industria.
- Score absoluto.
- Score relativo dentro del sector.
- Ranking global.
- Métricas usadas.
- Datos faltantes.
- Advertencias de comparabilidad.
- Motivo de la clasificación.

### Comparación requerida
Comparar `portfolio` y `sector-scan` sin modificar el primero:

- cantidad de candidatos;
- sectores cubiertos;
- primeros resultados;
- métricas disponibles;
- candidatos repetidos;
- datos faltantes;
- decisiones generadas.

## Fase 7: prueba controlada

### Objetivo
Probar el nuevo comando con bajo coste y bajo riesgo.

### Procedimiento

1. Ejecutar primero con una lista pequeña de tickers.
2. Revisar manualmente el reporte.
3. Ejecutar con un límite reducido por sector.
4. Comparar resultados con `portfolio`.
5. No integrar cambios en `portfolio` todavía.

### Criterio de aceptación
El nuevo comando debe producir resultados interpretables y cubrir sectores adicionales sin inventar calidad ni ocultar candidatos fuertes. Debe poder devolver cero compras cuando ningún candidato cumpla el estándar. En ningún caso debe recomendar solo para completar la representación sectorial.

## Validación final

Ejecutar:

```text
python -m pytest investmentops/tests/test_portfolio_sector_bias.py investmentops/tests/test_portfolio_recommendation.py -q --tb=short
```

Y todos los tests nuevos del comando `sector-scan`.

La entrega final debe incluir:

- archivos modificados;
- tests ejecutados y resultado;
- ejemplo de uso;
- diferencias entre `portfolio` y `sector-scan`;
- limitaciones conocidas;
- filtros mínimos y motivos de exclusión;
- confirmación de que no recomienda por liquidez, tamaño, popularidad o cobertura sectorial aislada;
- confirmación explícita de que `portfolio` no fue modificado.

## Prompt operativo para la IA

Lee este archivo y ejecuta únicamente una fase por sesión:

```text
Lee PLAN_SECTOR_SCAN_INCREMENTAL.md. Empieza por la fase indicada por el usuario. Si no se indica una fase, empieza por la Fase 0.

Trabaja de forma incremental. No edites archivos durante una fase de diagnóstico. Antes de cada edición, lee el código actual. Después de cada edición ejecuta el test más pequeño relacionado. Si falla un test, corrige la fase actual y no avances.

No modifiques el comando `portfolio` durante las primeras fases. No cambies pesos ni umbrales globales sin tests. No inventes métricas sectoriales, no mezcles monedas y no uses P/E con beneficios negativos.

El nuevo comando debe ser estricto. No recomiendes solo porque exista dinero,
liquidez, market cap, volumen, popularidad, dividendos, presencia en un screener
o pertenencia a un sector que queramos cubrir. Una recomendación `BUY` exige
calidad de datos, tesis fundamental, valoración razonable para su sector, riesgo
aceptable, score absoluto mínimo y score relativo competitivo. Si ningún candidato
cumple, devuelve `NO HAY CANDIDATOS ELEGIBLES`. Es mejor cero recomendaciones que
rellenar el resultado con empresas mediocres. Un candidato incompleto puede ser
`WATCH`, pero nunca `BUY` solo por tener un percentil relativo alto.

Al terminar la fase actual, entrega:
- qué revisaste o cambiaste;
- archivos afectados;
- tests ejecutados y resultado;
- riesgos o dudas;
- criterio para continuar.

Detente al terminar la fase. Espera instrucciones antes de iniciar la siguiente.
```
