# InvestmentOps

Herramienta CLI local de apoyo a la investigación previa a una decisión de inversión.

## Qué es InvestmentOps

InvestmentOps centraliza y estructura el proceso de investigación que, hoy,
suele hacerse a mano antes de invertir en una empresa a través de plataformas
como Tyba o Trii: revisar sus estados financieros, su valoración, su
evolución histórica, las noticias recientes que la afectan y cómo se compara
con empresas similares del mismo sector.

Es una herramienta de **apoyo al análisis**, con comandos de investigación,
screeners y revisión de cartera. Se ejecuta en local desde la línea de
comandos y usa modelos de lenguaje para interpretar datos financieros ya
calculados de forma determinística. Puede clasificar oportunidades y emitir
señales internas (`BUY`, `SELL`, `SIGNAL` o `NO_ACTION`) para ordenar el
análisis y activar alertas configuradas.

Principio rector: **el sistema informa y contextualiza; no ejecuta órdenes**.
Las señales no sustituyen el criterio del usuario y ninguna operación se
envía a un bróker automáticamente. Quien invierte sigue siendo, en todo
momento, quien decide.

## Qué NO es InvestmentOps

Para que el alcance del proyecto quede explícito:

- No es una aplicación SaaS ni tiene multi-tenancy.
- No tiene múltiples usuarios ni autenticación: es una herramienta personal,
  de un solo usuario.
- No tiene frontend web ni gráfico, ni expone una API REST.
- No es un gestor de portafolio completo: no ejecuta órdenes, no conecta con
  brókers ni sustituye un sistema contable de posiciones y rendimientos.
- No ejecuta automáticamente las señales: las presenta como apoyo para la
  decisión del usuario.

## Objetivos

InvestmentOps busca ayudar a responder, de forma estructurada y repetible,
las preguntas que normalmente hay que investigar manualmente antes de
invertir en una empresa:

1. ¿Esta empresa está financieramente sana?
2. ¿Está cara o barata (valoración)?
3. ¿Cómo han evolucionado sus ingresos?
4. ¿Cómo han evolucionado sus beneficios?
5. ¿Qué riesgos tiene?
6. ¿Qué noticias recientes podrían afectarla?
7. ¿Cómo se compara con empresas similares (comparables del sector)?
8. ¿Qué dirían distintas estrategias o escuelas de inversión (value, growth,
   calidad) sobre esta empresa?

Además, el sistema permite llevar un registro personal de qué empresas se
han investigado y cuándo, mantener una watchlist de empresas de interés, y
ejecutar la investigación de esa watchlist de forma programada, sin
intervención manual diaria.

## Arquitectura resumida

InvestmentOps es un monolito modular (no microservicios), operado
íntegramente desde la CLI. Los comandos normales son procesos puntuales; el
comando `monitor` es la excepción y mantiene un proceso local para ejecutar
los comandos configurados con cadencias independientes. Se organiza en capas
con responsabilidades claras:

- **CLI** — interpreta comandos y argumentos del usuario; no contiene
  lógica financiera ni de formateo de reportes.
- **Orquestador (core)** — coordina qué fuentes de datos consultar, qué
  análisis correr y qué reportes generar para una solicitud dada.
- **Fuentes de datos (data providers)** — módulos independientes que
  obtienen datos crudos de proveedores externos (financieros, noticias,
  comparables). El proveedor de datos financieros fundamentales activo se
  selecciona por configuración, sin acoplar el resto del sistema a uno en
  particular.
- **Normalización y almacenamiento (data layer)** — transforma los datos
  crudos de cada proveedor a un modelo interno común y los persiste
  localmente en una caché de archivos.
- **Motores de análisis (agentes de IA)** — interpretan el modelo de
  dominio normalizado y, cuando aplica, métricas ya calculadas de forma
  determinística en código, para producir hallazgos en lenguaje natural.
  El cálculo de las métricas nunca lo hace el modelo de lenguaje: solo las
  interpreta.
- **Interfaz de proveedores de IA** — abstrae la llamada a cualquier modelo
  de lenguaje detrás de un contrato común, para no acoplar el proyecto a un
  único proveedor de IA. El proveedor y modelo activos por defecto (y,
  opcionalmente, por agente) se seleccionan por configuración.
- **Reportes (report generators)** — traducen el resultado ensamblado de
  una investigación a Markdown y HTML.

Toda la configuración (API keys, rutas de caché, preferencias de salida)
vive en archivos locales; no hay gestión de usuarios ni sesiones. Para el
detalle completo de componentes y flujos, ver `ARCHITECTURE.md` en la raíz
del proyecto.

## Requisitos

- **Python 3.11** (ver `python-version`; el proyecto declara compatibilidad
  mínima con 3.10 en `pyproject.toml`, pero se desarrolla y prueba sobre
  3.11).
- Acceso a internet para consultar los proveedores de datos financieros y
  de IA configurados (Ollama, si se usa, corre localmente y no requiere
  acceso a internet).
- Una API key de un proveedor de datos financieros fundamentales
  soportado: **Financial Modeling Prep (FMP)** o **Finnhub** (ver "Cómo
  obtener las API Keys" más abajo). El proveedor activo se selecciona por
  configuración (`[data_providers.fundamentals].provider`); si no se
  configura nada, se usa FMP por defecto.
- Una API key de al menos un proveedor de IA soportado: **Anthropic**,
  **OpenAI**, **Gemini**, u **Ollama** (que corre localmente y normalmente
  no requiere API key). El proveedor activo por defecto se selecciona con
  `[ai_providers.default].provider`.

No se requiere ninguna base de datos externa ni ningún servidor: toda la
persistencia local (caché de datos normalizados, watchlist) se guarda como
archivos en el propio directorio del proyecto.

## Instalación

Clona el repositorio y colócate en su raíz antes de continuar con los pasos
siguientes (creación del entorno virtual, instalación de dependencias y
configuración).

```bash
git clone <url-del-repositorio>
cd investmentops
```

## Creación del entorno virtual

Se recomienda usar un entorno virtual dedicado, para no mezclar las
dependencias del proyecto con las del Python global del sistema.

```bash
python3.11 -m venv .venv
```

Activar el entorno virtual:

```bash
# Linux / macOS
source .venv/bin/activate

# Windows (PowerShell)
.venv\Scripts\Activate.ps1

# Windows (cmd)
.venv\Scripts\activate.bat
```

Mientras el entorno esté activo, el prompt de la terminal debería mostrar
`(.venv)` al inicio de la línea.

## Instalación de dependencias

Con el entorno virtual activado, instala el proyecto en modo editable junto
con sus dependencias de desarrollo (pruebas y lint):

```bash
pip install -e ".[dev]"
```

Esto instala:

- Las dependencias de ejecución del proyecto (definidas en
  `pyproject.toml`, ej. `requests`).
- Las dependencias de desarrollo (`pytest`, `ruff`), necesarias solo si vas
  a correr la suite de pruebas o el linter.

Si únicamente necesitas ejecutar la herramienta (sin correr pruebas ni
lint), puedes omitir el extra `[dev]`:

```bash
pip install -e .
```

## Configuración de `config.local.toml`

InvestmentOps lee su configuración (API keys, rutas de caché, preferencias
de salida) desde un archivo `config.local.toml` en la raíz del proyecto.
Este archivo **nunca se versiona** (ya está excluido en `.gitignore` bajo
el patrón `config.local.*`) porque contiene credenciales.

El repositorio incluye una plantilla versionada, `config.example.toml`, con
la misma estructura pero sin credenciales reales. Para crear tu
configuración local:

```bash
cp config.example.toml config.local.toml
```

Luego edita `config.local.toml` y completa los valores necesarios. Las
secciones relevantes de este archivo son:

- **`[cache]`** — ruta local donde se persisten los datos normalizados y el
  histórico de consultas (por defecto, `.investmentops_cache/`).
- **`[watchlist]`** — ruta del archivo local que guarda la lista de
  tickers de interés (por defecto, `watchlist.json`).
- **`[data_providers.fundamentals]`** — credenciales y proveedor activo de
  datos financieros fundamentales. El campo `provider` selecciona qué
  proveedor se usa: `"fmp"` (por defecto, si se deja vacío) o
  `"finnhub"`.
- **`[data_providers.fundamentals_finnhub]`** — credenciales de Finnhub, en
  una sección separada de `[data_providers.fundamentals]`, incluso cuando
  Finnhub está activo como proveedor.
- **`[data_providers.news]`**, **`[data_providers.comparables]`** —
  credenciales del proveedor de noticias y de comparables/empresas pares,
  respectivamente (hoy, ambos resuelven siempre contra FMP). Cada sección
  es independiente, aunque hoy las tres de datos apunten al mismo
  proveedor externo por defecto.
- **`[ai_providers.<nombre>]`** (ej. `[ai_providers.anthropic]`,
  `[ai_providers.openai]`, `[ai_providers.gemini]`, `[ai_providers.ollama]`) —
  credenciales del proveedor de IA correspondiente. Solo es necesario
  completar la sección del proveedor que efectivamente vayas a usar.
- **`[ai_providers.default]`** — proveedor y modelo de IA usados por
  cualquier agente de análisis que no tenga una asignación específica en
  `[agents]`.
- **`[agents]`** — mapeo opcional de qué proveedor de IA usa cada agente de
  análisis en particular, si se quiere anular el valor de
  `[ai_providers.default]` para alguno.
- **`[output]`** — formato de salida por defecto y carpeta donde se guardan
  los reportes generados.

El detalle completo de esta estructura, con la justificación de cada
decisión de formato y ubicación, está documentado en `CONFIGURATION.md`.

## Cómo obtener las API Keys

### Proveedor de datos financieros (FMP o Finnhub)

InvestmentOps usa, por defecto, **Financial Modeling Prep (FMP)** como
proveedor de datos financieros fundamentales, series históricas, noticias
y comparables. También soporta **Finnhub** como proveedor alternativo de
datos fundamentales (solo fundamentales: las series históricas de
tendencia/growth no están soportadas por Finnhub, y noticias/comparables
siguen resolviéndose siempre vía FMP). El proveedor activo se selecciona
con `[data_providers.fundamentals].provider` en `config.local.toml`
(vacío o ausente usa FMP; `"finnhub"` usa Finnhub).

**FMP:**

1. Ingresa a [financialmodelingprep.com](https://financialmodelingprep.com)
   y crea una cuenta.
2. Una vez dentro, accede a tu panel/dashboard de desarrollador, donde FMP
   muestra tu API key personal.
3. Copia esa API key: la usarás en las secciones `[data_providers.*]` de tu
   `config.local.toml` (ver más abajo).

FMP ofrece un nivel gratuito con límites de uso; si tu volumen de consultas
lo supera, revisa los planes pagos disponibles en su propio sitio.

**Finnhub (alternativo, solo datos fundamentales):**

1. Ingresa a [finnhub.io](https://finnhub.io) y crea una cuenta.
2. En tu panel, copia tu API key personal.
3. Esa API key va en `[data_providers.fundamentals_finnhub]` (sección
   separada de `[data_providers.fundamentals]`, incluso si activas
   Finnhub como proveedor).

### Proveedor de IA (Anthropic, OpenAI, Gemini, DeepSeek, OpenRouter u Ollama)

Los agentes de análisis invocan un modelo de lenguaje a través de la
interfaz común de proveedores de IA. InvestmentOps tiene integraciones
concretas para **Anthropic**, **OpenAI**, **Gemini**, **DeepSeek**,
**OpenRouter** y **Ollama** (modelos locales). El proveedor activo por
defecto se selecciona con `[ai_providers.default].provider`; solo es
necesario obtener y configurar la API key del proveedor que efectivamente
vayas a usar.

1. **Anthropic:** ingresa a
   [console.anthropic.com](https://console.anthropic.com), crea una
   cuenta (o inicia sesión), ve a la sección de **API Keys** y genera una
   nueva clave. Cópiala de inmediato: por motivos de seguridad, la
   consola solo la muestra una vez. Anthropic requiere que la cuenta
   tenga saldo/facturación configurada para poder invocar la API.
2. **OpenAI:** ingresa a la [plataforma de OpenAI](https://platform.openai.com),
   crea una cuenta (o inicia sesión) y genera una API key desde la
   sección correspondiente de tu cuenta.
3. **Gemini:** genera una API key para la API de Gemini desde la consola
   de desarrollador de Google correspondiente a tu cuenta.
4. **Ollama:** corre modelos de lenguaje localmente
   (`http://localhost:11434` por defecto) y normalmente **no requiere
   ninguna API key**. Solo necesitas tenerlo instalado y en ejecución en
   tu equipo, con el modelo que quieras usar ya descargado (ej.
   `ollama pull llama3`).

## Cómo configurar las API Keys

Con `config.local.toml` ya creado (ver "Configuración de
`config.local.toml`" más arriba), agrega las claves obtenidas en las
secciones correspondientes al/los proveedor(es) que vayas a usar. Ejemplo
con FMP + Anthropic (el par por defecto):

```toml
[data_providers.fundamentals]
provider = "fmp"          # "fmp" (por defecto) | "finnhub"
api_key = "tu-api-key-de-fmp"

[data_providers.news]
provider = "fmp"
api_key = "tu-api-key-de-fmp"

[data_providers.comparables]
provider = "fmp"
api_key = "tu-api-key-de-fmp"

[ai_providers.anthropic]
api_key = "tu-api-key-de-anthropic"

[ai_providers.default]
provider = "anthropic"   # anthropic | openai | gemini | ollama
model = "claude-sonnet-5"
```

Si en cambio prefieres Finnhub para datos fundamentales y/u OpenAI,
Gemini u Ollama para IA, agrega sus propias secciones (sin necesidad de
completar las de los proveedores que no vayas a usar):

```toml
[data_providers.fundamentals]
provider = "finnhub"

[data_providers.fundamentals_finnhub]
api_key = "tu-api-key-de-finnhub"

[ai_providers.openai]
api_key = "tu-api-key-de-openai"

[ai_providers.gemini]
api_key = "tu-api-key-de-gemini"

[ai_providers.ollama]
# Ollama corre localmente; normalmente no requiere api_key.
base_url = "http://localhost:11434"

[ai_providers.default]
provider = "openai"      # o "gemini" | "ollama"
model = "gpt-4o"
```

Notas:

- `[data_providers.fundamentals].provider` selecciona el proveedor de
  datos fundamentales activo (`"fmp"` por defecto, o `"finnhub"`).
  `[data_providers.fundamentals_finnhub]` guarda las credenciales de
  Finnhub en una sección separada de `[data_providers.fundamentals]`
  (FMP), aunque actives Finnhub como proveedor. Noticias y comparables
  siguen resolviéndose siempre contra FMP: `[data_providers.news]`/
  `[data_providers.comparables]` no tienen hoy un mecanismo de selección
  de proveedor.
- Aunque `[data_providers.fundamentals]`, `[data_providers.news]` y
  `[data_providers.comparables]` apuntan por defecto al mismo proveedor
  externo (FMP), son secciones independientes: cada una necesita su
  propia `api_key`, aunque en la práctica sea el mismo valor.
- `[ai_providers.default].provider` selecciona el proveedor de IA activo
  para cualquier agente que no tenga una asignación específica en
  `[agents]`: `"anthropic"`, `"openai"`, `"gemini"`, `"deepseek"`,
  `"openrouter"` u `"ollama"`. Solo hace falta completar la sección
  `[ai_providers.<proveedor>]` correspondiente al que efectivamente vayas a
  usar.
- `[ai_providers.default].model` acepta cualquier identificador de modelo
  válido para el proveedor configurado (ej. `"claude-sonnet-5"`,
  `"gpt-4o"`, `"gemini-pro"`, `"llama3"`).
- Si en el futuro quieres que un agente concreto use un proveedor de IA
  distinto al configurado en `[ai_providers.default]`, puedes anularlo por
  agente en la sección `[agents]` (ver `CONFIGURATION.md`).
- `config.local.toml` contiene credenciales reales: nunca lo compartas, lo
  subas a un repositorio, ni lo incluyas en capturas de pantalla o reportes
  de errores.

## Cómo ejecutar la aplicación

InvestmentOps se ejecuta como módulo de Python, con el entorno virtual
activado y `config.local.toml` ya configurado:

```bash
python -m investmentops <subcomando> [argumentos]
```

Todos los ejemplos de esta sección asumen que estás parado en la raíz del
proyecto (donde vive `config.local.toml`), ya que las rutas relativas de
caché (`.investmentops_cache/`), watchlist (`watchlist.json`) y reportes
(`reports/`, o lo que indique `[output].output_dir`) se resuelven contra el
directorio de trabajo actual.

## Comandos CLI disponibles

| Comando | Qué hace |
|---|---|
| `investigate TICKER [--format ...]` | Investiga una única empresa (salud financiera, valoración, evolución, noticias, comparables, lecturas por estrategia). |
| `compare TICKER1 TICKER2 [...]` | Investiga y compara dos o más empresas a la vez. |
| `history` | Lista las investigaciones previas guardadas en caché (empresa, fecha, tipos de datos disponibles). |
| `detail TICKER` | Muestra el detalle completo ya cacheado de una empresa, sin volver a consultar ningún proveedor. |
| `watchlist add TICKER` | Agrega una empresa a la watchlist local. |
| `watchlist remove TICKER` | Quita una empresa de la watchlist local. |
| `watchlist list` | Lista las empresas actuales de la watchlist. |
| `watchlist run` | Re-investiga todas las empresas de la watchlist de una sola vez, generando sus reportes y mostrando qué cambió desde la última ejecución. |
| `discover` | Escanea una lista de tickers con precios y volumen de yfinance, devuelve los top picks y puede ejecutar un backtest histórico. |
| `portfolio` | Analiza un universo y una cartera opcional; devuelve ranking, recomendación (`BUY`/`HOLD`/`SELL`/`WAIT`) y acciones sugeridas. |
| `portfolio-review` | Revisa únicamente las posiciones de `portfolio.toml` y genera recomendaciones de mantenimiento. |
| `earnings-screener` | Busca oportunidades de corto plazo combinando resultados, momentum, volumen, sentimiento y noticias. |
| `momentum-screener` | Busca oportunidades basadas en momentum, indicadores técnicos, volumen y noticias. |
| `opportunity-screener` | Busca operaciones de corto/mediano plazo con objetivos pequeños y control de riesgo. |
| `expectations` | Compara el crecimiento que descuenta el precio con el crecimiento histórico sostenible (reverse DCF). |
| `news-trading` | Detecta catalizadores recientes y puede investigar los tickers resultantes. |
| `monitor` | Ejecuta en paralelo los comandos de `[monitor].commands`, cada uno con su propio intervalo. |

A continuación, el detalle y un ejemplo completo de cada uno.

### `discover` — escanear y rankear tickers

```bash
python -m investmentops discover --universe watchlist --top 10 --backtest-days 90
python -m investmentops discover --universe file --file tickers.txt --top 5 --backtest-days 180 --ollama-summary
```

- `--universe watchlist`: usa los tickers almacenados en la watchlist local.
- `--universe file`: lee un archivo de texto con un ticker por línea.
- `--top N`: devuelve los N mejores resultados.
- `--backtest-days N`: si se indica, calcula un backtest histórico sobre los últimos N días usando yfinance.
- `--ollama-summary`: si se indica, genera un breve resumen de los top picks usando Ollama.

> Nota: el descubrimiento usa exclusivamente precios y volumen de yfinance. Ollama se usa solo para redactar el resumen cuando `--ollama-summary` está habilitado.

### `portfolio` — recomendar sobre un universo y tu cartera real

```bash
python -m investmentops portfolio
python -m investmentops portfolio --universe market --market world
python -m investmentops portfolio --universe market --market usa --top 10
python -m investmentops portfolio --portfolio-file portfolio.toml
```

- `portfolio` por defecto ya no lee `tickers_potential.txt`. Usa un universo dinámico resuelto desde `yfinance` según el mercado indicado con `--market`.
- `--universe market`: construye el universo desde el mercado objetivo de forma dinámica (por ejemplo `world`, `usa`, `canada`, `europe`, `latam`, `asia` o `australia`).
- `--universe file`: usa un archivo de texto con las empresas que quieres vigilar si quieres mantener un universo manual.
- `--universe watchlist`: usa la watchlist local como universo alternativo.
- `--portfolio-file`: archivo TOML con tu cartera real, efectivo disponible, perfil de riesgo y posiciones con cantidad y costo promedio. Si no existe, se asume una cartera vacía.
- `--top N`: limita la cantidad de candidatos a rankear en la recomendación final.
- `--backtest-days N`: si se indica, ejecuta un backtest simple sobre los últimos N días para estabilizar el ranking.

> Nota: el universo global por mercado se construye sobre la base de `yfinance`. Si el entorno actual no puede resolver la red/TLS de Yahoo, el comando no rompe el flujo y devuelve un universo vacío en lugar de fallar.

La salida devuelve una recomendación resumida (`BUY`/`HOLD`/`SELL`/`WAIT`), una lista ordenada de candidatos prioritarios, tu efectivo disponible, el perfil de riesgo, y acciones sugeridas por ticker con cantidades aproximadas cuando hay datos suficientes.

Ejemplo de archivo `portfolio.toml`:

```toml
[portfolio]
cash = 5000
risk_profile = "balanced"
max_position_pct = 0.12
cash_buffer = 500

[[portfolio.positions]]
ticker = "AAPL"
shares = 10
average_cost = 150

[[portfolio.positions]]
ticker = "MSFT"
shares = 5
average_cost = 250
```

Si quieres partir del ejemplo, copia `portfolio.example.toml` a `portfolio.toml` y edítalo con tus datos reales.

### `portfolio-review` — revisar la cartera actual

```bash
python -m investmentops portfolio-review
python -m investmentops portfolio-review --portfolio-file portfolio.toml
```

Analiza las posiciones declaradas en `portfolio.toml`, detecta acciones de
mantenimiento y guarda el reporte en la carpeta configurada. No modifica el
archivo de cartera ni ejecuta órdenes.

### `earnings-screener` y `momentum-screener` — detectar oportunidades

```bash
python -m investmentops earnings-screener
python -m investmentops momentum-screener --universe watchlist
python -m investmentops earnings-screener --ticker AAPL
```

Ambos screeners combinan datos de mercado, momentum, volumen y noticias. El
primero está orientado a eventos y resultados empresariales; el segundo, a
señales técnicas de momentum. Admiten `--ticker`, `--universe market|watchlist|file`,
`--market`, `--file`, `--limit` y `--output-dir` según el comando.

### `opportunity-screener` — buscar operaciones de corto plazo

```bash
python -m investmentops opportunity-screener
python -m investmentops opportunity-screener --universe watchlist --limit 10
python -m investmentops opportunity-screener --ticker AAPL
```

Evalúa objetivos, retorno esperado, volatilidad, liquidez, confianza y
relación recompensa/riesgo. El reporte distingue oportunidades operables de
`NO TRADE`; una clasificación positiva no implica ejecución automática.

### `expectations` — analizar expectativas incorporadas en el precio

```bash
python -m investmentops expectations
python -m investmentops expectations --universe watchlist --top 10
python -m investmentops expectations --ticker AAPL
```

Calcula un reverse DCF y compara el crecimiento implícito con el crecimiento
histórico sostenible. Clasifica cada empresa como `DESCUENTO_EXPECTATIVAS`,
`ALINEADO`, `PRIMA_EXPECTATIVAS` o `SIN_ANCLA`, sujeto a la disponibilidad de
datos.

### `news-trading` — radar de catalizadores recientes

```bash
python -m investmentops news-trading
python -m investmentops news-trading --days 3 --limit 5
python -m investmentops news-trading --investigate
python -m investmentops news-trading --ticker AAPL
```

Busca noticias recientes, resume posibles catalizadores y puede lanzar una
investigación adicional con `--investigate`. Los reportes individuales se
guardan en la carpeta indicada por `--output-dir`.

### `monitor` — ejecutar comandos con cadencias independientes

```bash
python -m investmentops monitor
python -m investmentops monitor --max-cycles 1
```

El monitor lee `[monitor].commands` y ejecuta cada entrada en su propio hilo.
`interval_seconds` define el intervalo predeterminado en segundos y
`[monitor.command_intervals]` permite sobrescribirlo por comando. El intervalo
se cuenta desde el final de una ejecución hasta el siguiente inicio.

Ejemplo:

```toml
[monitor]
interval_seconds = 1200
commands = [
  "portfolio",
  "portfolio-review",
  "earnings-screener",
  "news-trading --investigate",
  "opportunity-screener",
  "expectations",
]

[monitor.command_intervals]
portfolio = 600
portfolio-review = 1800
earnings-screener = 600
"news-trading --investigate" = 300
opportunity-screener = 300
expectations = 1800
```

`--max-cycles` sirve para pruebas controladas. Para ejecuciones periódicas
sin mantener un proceso abierto, usa el programador de tareas del sistema
operativo; consulta `AUTOMATION.md` y `AUTOMATION_SETUP.md`.

### `investigate` — investigar una empresa

```bash
python -m investmentops investigate TICKER
python -m investmentops investigate TICKER --format markdown
python -m investmentops investigate TICKER --format html
python -m investmentops investigate TICKER --format both
```

- `TICKER` (obligatorio): identificador bursátil de la empresa (ej. `AAPL`,
  `ECOPETROL.CL`).
- `--format` (opcional): controla el reporte guardado además de la salida en
  consola. Valores posibles: `markdown`, `html` o `both` (ambos formatos).
  Si se omite, se genera Markdown por defecto en `reports/`.

Ejemplo completo:

```bash
python -m investmentops investigate AAPL --format both
```

Salida esperada (resumida):
Investigación: AAPL
Generado: 2026-07-25T10:00:00+00:00

=== financial_health ===
La empresa muestra un margen neto saludable...
Métricas de soporte:

net_margin: 0.15
debt_to_revenue: 0.4
(Proveedor de IA: anthropic, modelo: claude-sonnet-5)

=== valuation ===
...

Reportes generados:

- reports/AAPL.md
- reports/AAPL.html
### `compare` — comparar dos o más empresas

```bash
python -m investmentops compare TICKER1 TICKER2 [TICKER3 ...]
```

- Requiere **al menos dos** tickers, sin límite máximo.
- Cada empresa se investiga de forma independiente (mismo flujo que
  `investigate`); un ticker inválido no detiene la investigación de los
  demás.
- Este comando no genera archivos de reporte por sí mismo: solo imprime el
  resultado de cada empresa en consola.

Ejemplo completo:

```bash
python -m investmentops compare AAPL MSFT GOOGL
```

Salida esperada (resumida): el mismo bloque de texto que produce
`investigate` para AAPL, seguido del de MSFT y del de GOOGL, cada uno con
su propio encabezado, análisis y (si corresponde) fallos parciales.

### `history` — listar investigaciones previas

```bash
python -m investmentops history
```

- Sin argumentos. Recorre la caché local (`.investmentops_cache/` por
  defecto) y muestra, por cada empresa con algo cacheado, su ticker, la
  fecha de la última vez que se obtuvo algún dato, y qué tipos de datos
  están disponibles.

Ejemplo completo:

```bash
python -m investmentops history
```

Salida esperada:
AAPL — última investigación: 2026-07-24T09:15:00+00:00
Datos disponibles: datos fundamentales, datos de mercado, serie histórica, noticias, comparables
MSFT — última investigación: 2026-07-20T08:00:00+00:00
Datos disponibles: datos fundamentales, datos de mercado
Si no hay ninguna investigación guardada:
No hay investigaciones previas guardadas.
### `detail` — ver el detalle cacheado de una empresa

```bash
python -m investmentops detail TICKER
```

- `TICKER` (obligatorio): la empresa de la que se quiere ver el detalle.
- Muestra los datos normalizados ya cacheados (estados financieros, datos
  de mercado, serie histórica, noticias, comparables) **sin** volver a
  consultar ningún proveedor externo. No incluye hallazgos de IA: esos
  nunca se persisten en la caché (solo se generan al ejecutar
  `investigate`).

Ejemplo completo:

```bash
python -m investmentops detail AAPL
```

Salida esperada (resumida):

Detalle de investigación: AAPL

Estados financieros normalizados:

- revenue: 1000000.0
- net_income: 150000.0
- debt: 400000.0
- source: fmp
- period_end: 2025-12-31

Datos de mercado:

- price: 185.5
...
Si el ticker no tiene nada cacheado:

No hay ninguna investigación previa guardada para 'NOPE'.
### `watchlist add` — agregar una empresa a la watchlist

```bash
python -m investmentops watchlist add TICKER
```

Ejemplo completo:

```bash
python -m investmentops watchlist add AAPL
```

Salida esperada:

Watchlist actual:

- AAPL

Agregar un ticker ya presente no lo duplica (operación idempotente).

### `watchlist remove` — quitar una empresa de la watchlist

```bash
python -m investmentops watchlist remove TICKER
```

Ejemplo completo:

```bash
python -m investmentops watchlist remove AAPL
```

Salida esperada:

La watchlist está vacía.

(o la lista restante, si quedan más tickers). Quitar un ticker que no está
en la lista no es un error.

### `watchlist list` — listar la watchlist actual

```bash
python -m investmentops watchlist list
```

Ejemplo completo:

```bash
python -m investmentops watchlist list
```

Salida esperada:

Watchlist actual:

- AAPL
- MSFT

o, si está vacía:

La watchlist está vacía.
### `watchlist run` — re-investigar toda la watchlist

```bash
python -m investmentops watchlist run
```

- Sin argumentos. Re-investiga, en el orden en que fueron agregadas, todas
  las empresas de la watchlist local, generando siempre sus reportes
  (Markdown y HTML) y mostrando qué cambió desde la última ejecución
  (noticias nuevas, variación de valoración por encima de un 5%).
- Un fallo en una empresa no detiene la re-investigación de las demás.
- Es el comando pensado para invocarse tanto manualmente como desde un
  scheduler del sistema operativo (`cron`, `launchd`, `systemd` timers,
  Task Scheduler) para automatizar la investigación diaria — ver
  `AUTOMATION.md`/`AUTOMATION_SETUP.md`.

Ejemplo completo:

```bash
python -m investmentops watchlist run
```

Salida esperada (resumida, por cada empresa de la watchlist):

Investigación: AAPL
Generado: 2026-07-25T07:00:00+00:00

=== financial_health ===
...

Cambios desde la última ejecución:

- Se encontraron 2 noticias nuevas desde la última ejecución.
- El precio subió un 6.3% desde la última ejecución (umbral: 5%).

Reportes generados:

- reports/AAPL.md
- reports/AAPL.html

========================================
Investigación: MSFT
...

Si la watchlist está vacía:

La watchlist está vacía; no hay ninguna empresa que re-investigar.

## Dónde se generan los reportes

Los reportes (`investigate --format ...` y `watchlist run`) se guardan en
el directorio indicado por `[output].output_dir` en `config.local.toml`
(por defecto, `reports/`, en la raíz del proyecto). El directorio se crea
automáticamente si no existe.

Cada empresa tiene su propio archivo, nombrado `<TICKER>.md`/`<TICKER>.html`
(el ticker siempre normalizado a mayúsculas, ej. `reports/AAPL.md`,
`reports/AAPL.html`). Una investigación nueva del mismo ticker
**sobrescribe por completo** el reporte anterior: no hay versionado ni
historial de reportes (el histórico de *datos* consultados sí se conserva
por separado, en la caché local, consultable con `history`/`detail`).

## Formatos de reporte

InvestmentOps genera dos formatos de reporte, ambos con el mismo contenido
y el mismo orden de secciones:

- **Markdown (`.md`)** — formato principal, pensado para guardarse en notas
  personales o en un repositorio propio. Legible en cualquier editor de
  texto.
- **HTML (`.html`)** — versión navegable de lo mismo, pensada para abrirse
  directamente en un navegador (sin necesidad de conexión a internet: no
  depende de ningún recurso externo).

Ambos formatos incluyen, en este orden: identidad de la empresa y fecha de
generación, salud financiera, valoración, evolución de ingresos y
beneficios, noticias recientes relevantes, comparables del sector,
lecturas por estrategia de inversión (value, growth, calidad) y, cuando
aplica (`watchlist run`), una sección de cambios desde la última ejecución.
Cada sección indica qué proveedor y modelo de IA generó su interpretación
(o si fue un cálculo puramente determinístico, sin IA).

## Cómo interpretar la salida de la aplicación

- **Cada sección es una lectura independiente.** Salud financiera,
  valoración, evolución en el tiempo, noticias, comparables y cada
  estrategia de inversión (value, growth, calidad) se presentan por
  separado. Los screeners pueden producir clasificaciones y señales como
  `BUY`, `SELL`, `SIGNAL`, `WATCH` o `NO_ACTION`, pero son apoyo para el
  análisis y no órdenes ejecutadas.
- **Las señales no llegan a un bróker.** `BUY`/`SELL` y las acciones
  sugeridas requieren revisión del usuario; InvestmentOps nunca envía órdenes
  de compra o venta.
- **"Métricas de soporte"** son los números ya calculados de forma
  determinística en código (nunca por el modelo de IA); el texto que las
  acompaña es la interpretación del modelo de lenguaje sobre esos mismos
  números.
- **"Limitaciones"** señala honestamente qué no se pudo calcular o qué
  dato no está disponible (ej. falta de datos de liquidez, un múltiplo no
  calculable por pérdidas, ausencia de empresas pares), en vez de omitirlo
  en silencio.
- **"(Proveedor de IA: ..., modelo: ...)"** indica qué modelo generó esa
  interpretación (el que hayas configurado en `[ai_providers.default]`, o
  el asignado por agente en `[agents]`). Cuando aparece
  `none`/`deterministic`, esa sección se calculó enteramente en código,
  sin invocar ningún modelo de lenguaje (ej. evolución de ingresos/
  beneficios, noticias relevantes, comparables).
- **"Fallos parciales"** (si aparece) lista qué fuente de datos o qué
  agente no pudo completarse en esa investigación concreta, sin que eso
  detenga el resto del resultado — las demás secciones siguen siendo
  válidas.
- **"Cambios desde la última ejecución"** (solo en `watchlist run`)
  describe hechos ya calculados (cantidad de noticias nuevas, dirección y
  magnitud de la variación de precio), nunca una sugerencia de qué hacer al
  respecto.

## Notificaciones por correo

Las notificaciones son opcionales y se configuran en `[notifications]`.
Permanecen desactivadas en `config.example.toml`; para Brevo se necesitan
credenciales y un remitente verificado.

La política de notificación aplica deduplicación, ventana de silencio,
cooldown y límite diario. Solo se envían señales fuertes y accionables; en
particular, `news-trading` no notifica candidatos que únicamente estén para
revisión ni resultados `NO INVERTIR` o `ESPERAR`. Los reportes y el histórico
de ejecuciones se conservan aunque no se envíe correo.

Ejemplo mínimo seguro:

```toml
[notifications]
enabled = true
provider = "brevo"
dry_run = true
min_interval_seconds = 21600
max_emails_per_day = 3
state_path = ".investmentops_cache/notifications_state.json"

[notifications.brevo]
# api_key = "..."       # preferiblemente BREVO_API_KEY
# sender_email = "..."  # preferiblemente BREVO_SENDER_EMAIL
# recipient = "..."     # preferiblemente BREVO_ALERT_RECIPIENT
```

Para ejecutar el monitor de forma puntual durante las pruebas, usa
`--max-cycles 1`. Para automatización recurrente, revisa
`AUTOMATION.md` y `AUTOMATION_SETUP.md`.