# InvestmentOps

Herramienta CLI local de apoyo a la investigación previa a una decisión de inversión.

## Qué es InvestmentOps

InvestmentOps centraliza y estructura el proceso de investigación que, hoy,
suele hacerse a mano antes de invertir en una empresa a través de plataformas
como Tyba o Trii: revisar sus estados financieros, su valoración, su
evolución histórica, las noticias recientes que la afectan y cómo se compara
con empresas similares del mismo sector.

Es una herramienta de **apoyo al análisis**, no un sistema de gestión de
portafolio ni un asesor automático. Se ejecuta completamente en local, desde
la línea de comandos, y usa modelos de lenguaje para interpretar datos
financieros ya calculados de forma determinística, presentando distintas
lecturas (salud financiera, valoración, evolución en el tiempo, noticias,
comparables, y lecturas por estrategia de inversión) de forma clara y
contrastable.

Principio rector: **el sistema informa y contextualiza, nunca decide por el
usuario**. En ningún punto del flujo se emite una recomendación de compra o
venta, ni un veredicto de inversión. Quien invierte sigue siendo, en todo
momento, quien decide.

## Qué NO es InvestmentOps

Para que el alcance del proyecto quede explícito:

- No es una aplicación SaaS ni tiene multi-tenancy.
- No tiene múltiples usuarios ni autenticación: es una herramienta personal,
  de un solo usuario.
- No tiene frontend web ni gráfico, ni expone una API REST.
- No administra portafolios: no hace seguimiento de posiciones, aportes,
  rendimientos, ni rebalanceo.
- No ejecuta ni conecta con órdenes de compra/venta en ningún bróker.
- No toma decisiones de inversión ni entrega recomendaciones prescriptivas.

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
íntegramente desde la CLI, sin servidor ni proceso persistente. Se organiza
en capas con responsabilidades claras:

- **CLI** — interpreta comandos y argumentos del usuario; no contiene
  lógica financiera ni de formateo de reportes.
- **Orquestador (core)** — coordina qué fuentes de datos consultar, qué
  análisis correr y qué reportes generar para una solicitud dada.
- **Fuentes de datos (data providers)** — módulos independientes que
  obtienen datos crudos de proveedores externos (financieros, noticias,
  comparables).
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
  único proveedor de IA.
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
  de IA configurados.
- Una API key de un proveedor de datos financieros fundamentales (ver
  "Cómo obtener las API Keys" más abajo).
- Una API key de al menos un proveedor de IA soportado (hoy, Anthropic es
  el único con una integración concreta implementada).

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
- **`[data_providers.fundamentals]`**, **`[data_providers.news]`**,
  **`[data_providers.comparables]`** — credenciales del proveedor de datos
  financieros fundamentales, de noticias y de comparables/empresas pares,
  respectivamente. Cada sección es independiente, aunque hoy las tres
  apunten al mismo proveedor externo.
- **`[ai_providers.<nombre>]`** (ej. `[ai_providers.anthropic]`) —
  credenciales del proveedor de IA correspondiente.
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

### Proveedor de datos financieros (Financial Modeling Prep)

InvestmentOps usa **Financial Modeling Prep (FMP)** como proveedor de datos
financieros fundamentales, series históricas, noticias y comparables.

1. Ingresa a [financialmodelingprep.com](https://financialmodelingprep.com)
   y crea una cuenta.
2. Una vez dentro, accede a tu panel/dashboard de desarrollador, donde FMP
   muestra tu API key personal.
3. Copia esa API key: la usarás en las secciones `[data_providers.*]` de tu
   `config.local.toml` (ver más abajo).

FMP ofrece un nivel gratuito con límites de uso; si tu volumen de consultas
lo supera, revisa los planes pagos disponibles en su propio sitio.

### Proveedor de IA (Anthropic)

Los agentes de análisis invocan un modelo de lenguaje a través de la
interfaz común de proveedores de IA. Hoy, la única integración concreta
implementada es **Anthropic**.

1. Ingresa a [console.anthropic.com](https://console.anthropic.com) y crea
   una cuenta (o inicia sesión si ya tienes una).
2. En la consola, ve a la sección de **API Keys** y genera una nueva clave.
3. Copia esa clave de inmediato: por motivos de seguridad, la consola solo
   la muestra una vez.
4. Anthropic requiere que la cuenta tenga saldo/facturación configurada
   para poder invocar la API; revisa la sección de facturación de la
   consola si es tu primera vez usándola.

## Cómo configurar las API Keys

Con `config.local.toml` ya creado (ver "Configuración de
`config.local.toml`" más arriba), agrega las claves obtenidas en las
secciones correspondientes:

```toml
[data_providers.fundamentals]
provider = "fmp"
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
provider = "anthropic"
model = "claude-sonnet-5"
```

Notas:

- Aunque `[data_providers.fundamentals]`, `[data_providers.news]` y
  `[data_providers.comparables]` apuntan hoy al mismo proveedor externo
  (FMP), son secciones independientes: cada una necesita su propia
  `api_key`, aunque en la práctica sea el mismo valor.
- `[ai_providers.default].model` acepta cualquier identificador de modelo
  válido para el proveedor configurado (ej. `"claude-sonnet-5"`,
  `"claude-haiku-4-5"`).
- Si en el futuro quieres que un agente concreto use un proveedor de IA
  distinto al configurado en `[ai_providers.default]`, puedes anularlo por
  agente en la sección `[agents]` (ver `CONFIGURATION.md`).
- `config.local.toml` contiene credenciales reales: nunca lo compartas, lo
  subas a un repositorio, ni lo incluyas en capturas de pantalla o reportes
  de errores.