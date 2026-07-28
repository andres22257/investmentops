# investmentops/ai_providers/EXTENDING.md
# Cómo agregar un nuevo proveedor de IA

Cubre la tarea "Dejar documentado (sin implementar aún si no es necesario
para el MVP) cómo se sumarían las integraciones restantes (Gemini,
Claude, OpenAI, Ollama) sin modificar la interfaz ni los agentes"
(TASKS.md, Fase 1, "Interfaz de proveedores de IA"), revisada en la
tarea "Revisar `investmentops/ai_providers/EXTENDING.md` y actualizarlo
únicamente si algún paso documentado no coincidió con la implementación
real" (TASKS.md, Fase 10, "Proveedores de IA adicionales").

Este documento **no implementa** ninguna integración nueva: describe el
procedimiento ya seguido para sumar Anthropic (Fase 1), OpenAI, Gemini y
Ollama (Fase 10) — las cuatro integraciones concretas ya implementadas
hoy (ver `investmentops/ai_providers/anthropic_provider.py`,
`openai_provider.py`, `gemini_provider.py`, `ollama_provider.py`) —, de
forma que quien sume un proveedor futuro no tenga que redescubrir el
patrón ni, por error, termine modificando el contrato
(`investmentops.ai_providers.contracts`), el mecanismo de selección
(`investmentops.ai_providers.selection`) o cualquier agente de análisis
ya implementado.

## Revisión (Fase 10): el procedimiento coincidió con la implementación real

Al implementar OpenAI, Gemini y Ollama (Fase 10, "Proveedores de IA
adicionales") se confirmó que el procedimiento ya documentado aquí
coincidió, paso a paso, con lo realmente implementado: módulo nuevo por
proveedor sin tocar los existentes, misma firma de `complete`, resolución
de credenciales desde `config.local.toml` con el mismo criterio (`model`
siempre desde `[ai_providers.default].model`), traducción de cualquier
fallo a `AIProviderError`, sin modificar `contracts.py`/`selection.py`
ni ningún agente de análisis, y pruebas mockeando la llamada HTTP. La
única excepción prevista y ya documentada — Ollama no exige `api_key`
por correr localmente — también se cumplió tal cual estaba anticipado en
el paso 3 de abajo.

La única desalineación encontrada está en las dos secciones siguientes
("Quién decide qué clase concreta instanciar" y "Fuera de alcance"),
que afirmaban que no existía un factory/registro central — eso dejó de
ser cierto en cuanto se implementó `investmentops/ai_providers/factory.py`
(tarea "Implementar la invocación al proveedor de IA configurado...",
Fase 1), y se reutilizó sin cambios para registrar OpenAI/Gemini/Ollama
en esta misma fase. Se corrigen a continuación; el resto del documento
queda intacto.

## Por qué esto no requiere tocar la interfaz ni los agentes

`AIProvider` (ver `contracts.py`) es un `Protocol` estructural: cualquier
objeto con un método `complete(prompt, data=None) -> AIProviderResponse`
lo cumple, sin heredar de una clase base ni registrarse en ningún lugar
central. Los agentes de análisis reciben una instancia que cumple ese
contrato; no conocen ni les importa si por dentro es Anthropic, OpenAI,
Gemini u Ollama. Por eso agregar un proveedor nuevo es un cambio
puramente aditivo.

## Procedimiento (tomando `anthropic_provider.py` como plantilla)

1. **Crear un módulo nuevo** en `investmentops/ai_providers/`, por
   ejemplo `gemini_provider.py`, `openai_provider.py` u
   `ollama_provider.py`. No modificar `anthropic_provider.py` ni
   `contracts.py`.

2. **Implementar una clase con un método `complete`** con la misma
   firma que exige `AIProvider.complete` (`prompt: str`,
   `data: Mapping[str, Any] | None = None`) que devuelva
   `AIProviderResponse(content=..., provider=..., model=..., generated_at=...)`.
   El campo `provider` debe ser el identificador de texto libre que se
   usará como nombre de sección en `config.local.toml` (ej.
   `"gemini"`, `"openai"`, `"ollama"`), consistente con
   `ProviderMetadata.source` y con `[ai_providers.<nombre>]` en
   `config.example.toml` (ver CONFIGURATION.md).

3. **Resolver credenciales desde `config.local.toml` cuando no se
   pasan por argumento**, igual que `AnthropicAIProvider.__init__`:
   - `api_key` desde `[ai_providers.<nombre>]` (Ollama normalmente no
     la necesita, ya que corre localmente — confirmado en la
     implementación real: `OllamaAIProvider.__init__` no levanta
     `AIProviderError` si falta, a diferencia de OpenAI/Gemini).
   - `base_url` desde `[ai_providers.<nombre>]`, con un valor por
     defecto razonable si no está configurado (ej. la URL local de
     Ollama, ya presente como ejemplo en `config.example.toml`:
     `http://localhost:11434`).
   - `model` desde `[ai_providers.default].model`, siguiendo el mismo
     criterio ya documentado en `selection.py` (no existe hoy un campo
     `model` por proveedor).
   - Si falta una credencial imprescindible (ej. `api_key` en Gemini u
     OpenAI), levantar `AIProviderError` en el constructor, nunca
     continuar con un valor inventado.

4. **Traducir cualquier fallo a `AIProviderError`**, nunca dejar
   escapar una excepción específica del SDK/HTTP del proveedor (de
   red, autenticación, límite de tasa, formato de respuesta
   inesperado, respuesta sin texto interpretable). Ver
   `anthropic_provider.py`/`openai_provider.py`/`gemini_provider.py`/
   `ollama_provider.py` para los casos mínimos a cubrir.

5. **No modificar `investmentops/ai_providers/selection.py`.** Ese
   módulo solo resuelve *qué nombre* de proveedor le corresponde a un
   agente (ej. `"gemini"`); no instancia ninguna clase concreta. Sumar
   un proveedor nuevo no cambia esa resolución.

6. **No modificar ningún agente de análisis.** Un agente recibe la
   instancia de `AIProvider` ya construida (por quien lo construye/
   registra); no decide ni conoce qué proveedor es.

7. **Registrar la clase nueva en `investmentops/ai_providers/factory.py`**
   (`_PROVIDER_FACTORIES["<nombre>"] = <Clase>`), el mecanismo genérico
   ya implementado que traduce un nombre de proveedor a su clase
   concreta (ver "Quién decide qué clase concreta instanciar" más
   abajo). Es un cambio puramente aditivo: no modifica ninguna entrada
   ya existente del mapeo ni `build_ai_provider`.

8. **(Opcional) Re-exportar la clase nueva** desde
   `investmentops/ai_providers/__init__.py`, siguiendo el mismo patrón
   ya usado — aunque esto no es estrictamente necesario, ya que nada
   impide importar la clase directamente desde su propio módulo (así
   se hizo para OpenAI/Gemini/Ollama: no se re-exportan desde
   `__init__.py`, solo desde `factory.py`).

9. **Escribir pruebas mockeando la llamada HTTP/SDK del proveedor**
   (nunca hacer una llamada de red real en las pruebas), siguiendo el
   mismo patrón de `investmentops/tests/test_ai_providers_anthropic.py`
   (y, ya como referencia adicional, `test_ai_providers_openai.py`/
   `test_ai_providers_gemini.py`).

## Quién decide qué clase concreta instanciar

Ese paso — tomar el `provider` (texto) que devuelve
`resolve_agent_provider` y construir la clase `AIProvider` concreta
correspondiente (`AnthropicAIProvider`, `OpenAIAIProvider`,
`GeminiAIProvider`, `OllamaAIProvider`, etc.) — **ya existe** como
mecanismo genérico: `investmentops.ai_providers.factory.build_ai_provider`,
respaldado por el mapeo explícito `_PROVIDER_FACTORIES` (nombre de
proveedor -> clase concreta). Quien construya un agente de análisis
resuelve el nombre con `resolve_agent_provider` y luego instancia la
clase concreta con `build_ai_provider(nombre, config=...)`, sin conocer
ni importar directamente ninguna clase de proveedor.

Sumar un proveedor nuevo a este mecanismo es, por diseño, un cambio
puramente aditivo: se agrega una entrada a `_PROVIDER_FACTORIES` (paso 7
del procedimiento de arriba), sin modificar `build_ai_provider`,
`contracts.py`, `selection.py` ni ninguna entrada ya existente del
mapeo — tal como se hizo, sin incidentes, al registrar OpenAI, Gemini y
Ollama en la Fase 10.

## Fuera de alcance de este documento

- Implementar cualquier integración adicional a las cuatro ya existentes
  (Anthropic, OpenAI, Gemini, Ollama): se hará como tarea separada si el
  MVP lo requiere.
- Modificar `investmentops.ai_providers.factory`/`_PROVIDER_FACTORIES`
  más allá de agregar una entrada nueva por proveedor: ese mecanismo ya
  está implementado y estable (ver "Quién decide qué clase concreta
  instanciar" arriba).