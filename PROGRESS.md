# PROGRESS.md

**Última actualización:** 2026-07-27

## Última tarea completada

Fase 10, "Proveedores de IA adicionales": "Revisar
`investmentops/ai_providers/EXTENDING.md` y actualizarlo únicamente si
algún paso documentado no coincidió con la implementación real de
alguno de los tres proveedores nuevos."

Se revisó el procedimiento documentado en `EXTENDING.md` contra la
implementación real de `OpenAIAIProvider`, `GeminiAIProvider` y
`OllamaAIProvider` (ya implementadas y registradas en tareas anteriores
de esta misma fase). El procedimiento paso a paso coincidió en todo,
salvo dos secciones desactualizadas: "Quién decide qué clase concreta
instanciar" y "Fuera de alcance" afirmaban que no existía un
factory/registro central de proveedores de IA, algo que dejó de ser
cierto desde que `investmentops/ai_providers/factory.py` se implementó
(Fase 1) y se reutilizó para registrar los tres proveedores nuevos
(Fase 10). Se corrigieron ambas secciones y se agregó un paso explícito
de registro en el factory al procedimiento (nuevo paso 7). No se
modificó ningún código Python.

## Archivos creados o modificados

Modificados:
- `investmentops/ai_providers/EXTENDING.md`
- `TASKS.md`
- `PROGRESS.md`

## Próxima tarea recomendada

Fase 10, "Diseño del mecanismo de selección/factory para proveedores de
datos": "Documentar la decisión de mecanismo de selección de proveedor
de datos fundamentales vía configuración local..." (nuevo archivo
`investmentops/data_providers/PROVIDER_SELECTION.md`).