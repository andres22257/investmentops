# InvestmentOps — Configuración local

Este documento define **el formato y la ubicación** del archivo de
configuración local de InvestmentOps, conforme a lo descrito en
`ARCHITECTURE.md` (sección "Manejo de configuración y credenciales"):

> "La configuración (API keys de proveedores de datos, API keys/endpoints
> de proveedores de IA, qué proveedor de IA usa cada agente, preferencias
> de formato de salida, rutas de caché) se gestiona mediante archivos de
> configuración locales, no mediante un sistema de gestión de usuarios."

Esta tarea **solo define** el formato, la ubicación y la estructura del
archivo. La lógica que lo lee al iniciar el sistema es una tarea
posterior y separada (ver `TASKS.md`, "Implementar la carga de ese
archivo de configuración al iniciar el sistema").

## Formato elegido: TOML

Se eligió **TOML** en vez de YAML, JSON o `.env`, por los siguientes
motivos:

- El proyecto ya usa TOML para su propia metadata (`pyproject.toml`), lo
  que mantiene un único formato de configuración en todo el repositorio.
- Python 3.11 (versión fijada en `.python-version`) incluye `tomllib` en
  la librería estándar para lectura de TOML, sin sumar una dependencia
  externa nueva solo para parsear configuración.
- A diferencia de `.env` (pares clave-valor planos), TOML permite
  estructurar la configuración en secciones (`[cache]`, `[ai_providers]`,
  etc.), lo cual es necesario aquí porque hay varios proveedores de datos
  y de IA, cada uno con sus propias credenciales.
- A diferencia de YAML, TOML no depende de la indentación para expresar
  estructura y no requiere una librería externa para escribirlo/leerlo en
  Python 3.11+, lo que reduce superficie de error en un archivo que
  contiene credenciales.

## Ubicación

- **Archivo real de configuración (con credenciales):** `config.local.toml`,
  en la **raíz del proyecto**.
  - Ya está excluido de git por el patrón `config.local.*` definido en
    `.gitignore` desde la tarea de configuración del entorno. No requiere
    cambios adicionales al `.gitignore`.
  - Este archivo **no se versiona** y **no se distribuye**: cada usuario
    lo crea localmente a partir de la plantilla.
- **Plantilla versionada (sin credenciales reales):** `config.example.toml`,
  también en la raíz del proyecto. Se versiona en git para que cualquiera
  que clone el proyecto sepa qué claves de configuración existen y con
  qué estructura, sin exponer ningún secreto.

Bootstrap esperado para un usuario nuevo del proyecto:

```bash
cp config.example.toml config.local.toml
# luego editar config.local.toml y completar las API keys reales
```
## Estructura del archivo

El archivo se organiza en las siguientes secciones, alineadas con lo que
exige `ARCHITECTURE.md`:

- **`[cache]`** — ruta local donde la capa de normalización y
  almacenamiento (`investmentops.data_layer`) persiste los datos
  normalizados y el histórico de consultas.
- **`[watchlist]`** — ruta local del archivo único que persiste la
  watchlist (Fase 8, ver `investmentops/data_layer/WATCHLIST_MODEL.md`):
  una lista simple de tickers de interés del usuario, sin ningún dato de
  portafolio (posiciones, montos, rendimientos). A diferencia de
  `[cache]` (un archivo por ticker), la watchlist es un único archivo
  compartido (`watchlist.json` por defecto).
- **`[data_providers.<nombre>]`** — una sección por proveedor de datos
  configurado (ej. `[data_providers.fundamentals]` para el proveedor de
  datos financieros fundamentales de la Fase 1, `[data_providers.news]`
  para el proveedor de noticias de la Fase 4, ver
  `investmentops/data_providers/NEWS_PROVIDER.md`, y
  `[data_providers.comparables]` para el proveedor de empresas
  pares/comparables de la Fase 5, ver
  `investmentops/data_providers/COMPARABLES_PROVIDER.md`). Cada una
  guarda su propia API key y, si aplica, la URL base del proveedor —
  incluso si varias secciones apuntan hoy al mismo proveedor externo
  (como `fundamentals`, `news` y `comparables`, las tres resueltas hoy
  contra FMP), se mantienen separadas para no acoplar accidentalmente su
  configuración.
- **`[ai_providers.<nombre>]`** — una sección por proveedor de IA
  soportado por la interfaz común (`investmentops.ai_providers`):
  `anthropic`, `gemini`, `openai`, `ollama`. Cada una guarda su API key
  (u otro dato de acceso) y, si aplica, su endpoint/URL base — relevante
  sobre todo para Ollama, que corre de forma local.
- **`[ai_providers.default]`** — proveedor y modelo de IA usados por
  cualquier agente que no tenga una asignación específica en `[agents]`.
- **`[agents]`** — mapeo explícito de qué proveedor de IA usa cada agente
  de análisis (por su identificador, el mismo que se usa para localizar
  su prompt en `prompts/`, ver `prompts/README.md`). Si un agente no
  aparece aquí, se asume `[ai_providers.default]`. Esto es lo que permite
  cambiar el proveedor de un agente puntual sin tocar su código
  (principio de independencia de proveedor de `ARCHITECTURE.md`).
- **`[output]`** — preferencias de formato de salida de reportes
  (relevante desde la Fase 2) y la carpeta donde se guardan.

La estructura completa y comentada vive en `config.example.toml`.

## Stack recomendado: Ollama + Gemini + yfinance

Combinación que no requiere ninguna suscripción de pago:

- **yfinance** como fuente de datos fundamentales, de mercado, de
  noticias y de comparables. No necesita API key.
- **Ollama** como proveedor de IA local (privado, sin costo por token,
  funciona sin conexión una vez descargado el modelo).
- **Gemini** como proveedor de IA en la nube, para los agentes donde se
  prefiera un modelo más capaz que el local.

```toml
[data_providers.fundamentals]
provider = "yfinance"

[data_providers.news]
provider = "yfinance"

[data_providers.comparables]
provider = "yfinance"

[ai_providers.ollama]
base_url = "http://localhost:11434"
model = "llama3"

[ai_providers.gemini]
api_key = "tu-api-key-aqui"
model = "gemini-flash-latest"

[ai_providers.default]
provider = "gemini"

[agents]
# Se puede mezclar: los agentes más exigentes van a Gemini y el resto se
# resuelve en local, sin costo ni límite de cuota.
financial_health = "ollama"
growth = "ollama"
valuation = "gemini"
```

### El modelo se configura por proveedor

Un identificador de modelo solo es válido dentro de su proveedor:
`"llama3"` no existe en Gemini y `"gemini-flash-latest"` no existe en
Ollama. Por eso cada `[ai_providers.<nombre>]` admite su propio campo
`model`, y la resolución sigue este orden:

1. `[ai_providers.<proveedor>].model`.
2. `[ai_providers.default].model`, **solo** si
   `[ai_providers.default].provider` coincide con ese proveedor (o no
   está definido). El modelo del bloque `default` pertenece al proveedor
   predeterminado y no se le impone a los demás.
3. El valor por defecto de la propia integración.

Con un único proveedor configurado basta con `[ai_providers.default]`,
como antes. En cuanto se mezclan proveedores en `[agents]`, cada uno
necesita el `model` de su propia sección.

Conviene usar el identificador de la API (`gemini-flash-latest`) y no el
nombre para mostrar (`Gemini 2 Flash`): con un nombre para mostrar el
proveedor tiene que consultar el catálogo de modelos para traducirlo,
lo que añade una consulta HTTP. El sufijo `-latest` evita tener que
actualizar la configuración cuando Google publica una versión nueva.

### Requisitos y fallos frecuentes

**Ollama** debe estar corriendo *y* tener el modelo descargado. Son dos
cosas distintas: el servicio puede responder y aun así rechazar la
solicitud con un 404 porque el modelo no está en disco.

```powershell
ollama serve                      # inicia el servicio
ollama list                       # modelos ya descargados
ollama pull llama3                # descarga el modelo configurado
```

Si el modelo falta, `OllamaAIProvider` propaga el motivo real que
devuelve el servicio (`model '<modelo>' not found, try pulling it
first`) junto con el comando exacto a ejecutar.

**Gemini** requiere API key. Si el modelo configurado no existe para esa
key, el proveedor busca automáticamente un modelo alternativo compatible
(solo ante un 404, y sin reintentar un modelo ya fallido). Un 429 es
límite de cuota, no un problema del modelo: se reporta tal cual, sin
cambiar de modelo, porque hacerlo no resolvería nada.

**yfinance** consulta Yahoo Finance por HTTPS. En redes corporativas que
interceptan TLS, la conexión falla con un error de certificado
autofirmado. No es un problema del proyecto: hay que exportar el
certificado raíz de la organización a un archivo `.pem` y apuntar estas
variables de entorno a él.

```powershell
$env:CURL_CA_BUNDLE     = "C:\ruta\ca-corporativo.pem"
$env:REQUESTS_CA_BUNDLE = "C:\ruta\ca-corporativo.pem"
$env:SSL_CERT_FILE      = "C:\ruta\ca-corporativo.pem"
```

Las tres son necesarias: `yfinance` usa `curl_cffi` para algunas
llamadas y `requests` para otras.

### Limitaciones conocidas de yfinance

- **Comparables**: Yahoo no publica una lista curada de pares como la de
  FMP. El proveedor los deriva de la industria del emisor
  (`Ticker.info["industryKey"]` → `Industry.top_companies`), cayendo al
  sector solo si la industria no está disponible. Son empresas del mismo
  negocio, pero no una selección de comparables verificada, por lo que la
  procedencia se marca con confiabilidad `"media"`. Si no hay
  clasificación, la lista queda vacía y el análisis lo declara como
  limitación explícita en vez de inventar pares.
- **Cobertura**: los estados financieros suelen llegar hasta 4 periodos
  anuales, menos que los 5 que ofrecen otros proveedores. Los
  estadísticos de serie lo reflejan en `period_count`.

## Seguridad

- `config.local.toml` nunca debe compartirse ni subirse a un repositorio
  remoto; el `.gitignore` ya lo excluye.
- `config.example.toml` debe mantenerse siempre con valores vacíos o de
  ejemplo (`""`, `"tu-api-key-aqui"`), nunca con credenciales reales.
- Si en el futuro se agrega un nuevo proveedor de datos o de IA (ver
  "Extensibilidad" en `ARCHITECTURE.md`), su sección correspondiente debe
  añadirse tanto a `config.example.toml` como a este documento, sin
  modificar las secciones de los proveedores ya existentes.

## Fuera de alcance de esta tarea

- La lectura/parseo de `config.local.toml` al iniciar el sistema (tarea
  siguiente en `TASKS.md`).
- La validación de que las claves requeridas estén presentes.
- Cualquier lógica de negocio que consuma estos valores (eso corresponde
  a las capas `investmentops.data_providers`, `investmentops.ai_providers`
  y `investmentops.data_layer`, aún sin implementar).