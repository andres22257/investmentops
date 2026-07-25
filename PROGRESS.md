# PROGRESS.md

**Última actualización:** 2026-07-25

## Última tarea completada

Revisión de la estrategia de pruebas (sin implementar funcionalidad
nueva), a pedido explícito, sobre el estado actual del roadmap (Fases
1-9 completas en TASKS.md).

### Qué se revisó y corrigió

- `pyproject.toml`: `[tool.pytest.ini_options].testpaths` apuntaba a
  `"tests"` (carpeta inexistente); se corrigió a
  `"investmentops/tests"`, la ubicación real de todos los tests.
- `investmentops/tests/test_core_orchestrator_normalization.py`:
  eliminado. Importaba `fetch_normalized_data`, función que no existe en
  `investmentops/core/orchestrator.py` (import roto). Era además
  duplicado y obsoleto: la misma cobertura (Fase 1, "paso de datos
  crudos a la capa de normalización") ya vive, correcta y actualizada,
  en `test_core_orchestrator.py` sobre `fetch_and_normalize`.
- `investmentops/tests/test_ai_providers_selection.py`: renombrado a
  `test_data_layer_normalization_series.py` (mismo contenido intacto):
  el archivo probaba `financial_statement_series_from_raw`, no
  `ai_providers.selection`, pese a su nombre.
- Nuevo `investmentops/tests/test_ai_providers_selection.py`: cobertura
  directa y faltante de `resolve_agent_provider`
  (`investmentops/ai_providers/selection.py`), antes solo ejercida
  indirectamente vía `test_analysis_engines_financial_health_invoke.py`.
- Nuevo `TESTING.md`: guía de instalación, ejecución de tests (completa
  e individual) y manejo de fallos.

No se encontraron dependencias de desarrollo faltantes ni otros imports
rotos tras revisar el resto de la suite contra los módulos reales.

## Archivos creados o modificados

Creados:
- `TESTING.md`
- `investmentops/tests/test_data_layer_normalization_series.py`
  (renombrado desde `test_ai_providers_selection.py`, contenido sin cambios)
- `investmentops/tests/test_ai_providers_selection.py` (nuevo, contenido real)

Modificados:
- `pyproject.toml`

Eliminados:
- `investmentops/tests/test_core_orchestrator_normalization.py`

## Próxima tarea recomendada

Ninguna tarea de código pendiente queda en `TASKS.md` (Fases 1-9
completas). Quedan solo los puntos de "Verificación" manual de cada
fase, no delegables a esta conversación.