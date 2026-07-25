# TESTING.md

Guía rápida para instalar dependencias y ejecutar la suite de pruebas de InvestmentOps.

## 1. Instalar dependencias

Desde la raíz del proyecto, con Python 3.11 (ver `python-version`):

```bash
python -m venv .venv
source .venv/bin/activate   # En Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

Esto instala el proyecto en modo editable junto con sus dependencias de
desarrollo (`pytest`, `ruff`), definidas en `pyproject.toml`.

## 2. Ejecutar todos los tests

```bash
pytest
```

`pyproject.toml` ya fija `testpaths = ["investmentops/tests"]`, por lo
que no hace falta indicar la ruta manualmente. Para ver más detalle:

```bash
pytest -v
```

## 3. Ejecutar un test individual

Por archivo completo:

```bash
pytest investmentops/tests/test_cli.py
```

Por una única función de test dentro de un archivo:

```bash
pytest investmentops/tests/test_cli.py::test_parse_args_investigate_returns_command_and_ticker
```

Por coincidencia de nombre (útil para correr varios tests relacionados
sin escribir la ruta completa):

```bash
pytest -k "watchlist"
```

## 4. Qué resultado se debería obtener

Al correr `pytest` sobre un checkout limpio del proyecto, todos los
tests deberían pasar (`PASSED`), sin errores de recolección (`ERROR`) ni
fallos (`FAILED`). Ninguna prueba hace llamadas de red reales: todas las
integraciones externas (FMP, Anthropic) están mockeadas con
`unittest.mock.patch` sobre `requests.get`/`requests.post`, por lo que
la suite corre completa sin conexión a internet ni credenciales reales.

Al final de la ejecución, pytest muestra un resumen como:
=========== XXX passed in Y.YYs ===========
Un número de tests que crece con cada fase del roadmap (ver `TASKS.md`)
es esperable; lo relevante es que ninguno aparezca como `FAILED` o
`ERROR`.

## 5. Qué hacer si algún test falla

1. **Leer el traceback completo.** Pytest muestra la aserción que falló
   y el valor recibido vs. el esperado; casi siempre el problema está
   ahí, no en la infraestructura de pruebas.
2. **Confirmar que las dependencias están al día**: `pip install -e ".[dev]"`
   de nuevo, sobre todo tras hacer `git pull` o cambiar de rama.
3. **Aislar el fallo**: volver a correr solo ese test
   (`pytest ruta/al/archivo.py::nombre_del_test -v`) para descartar
   efectos de otros tests.
4. **Revisar si el fallo es de un `ImportError`/`ModuleNotFoundError`**
   en la fase de recolección (aparece antes de que corra ningún test):
   normalmente indica que un archivo de test quedó desalineado con una
   función o módulo que cambió de nombre o se eliminó. Revisar el
   módulo real (`investmentops/...`) contra lo que importa el test.
5. **Si el fallo es en un test que usa `unittest.mock.patch`** sobre
   `requests.get`/`requests.post`, confirmar que el `side_effect`/
   `return_value` mockeado sigue coincidiendo con la forma esperada por
   el código real (ej. si el código ahora hace una llamada HTTP
   adicional, el mock necesita un `side_effect` con un elemento más).
6. **No editar el test para "hacerlo pasar" sin entender la causa.** Si
   el comportamiento del código cambió intencionalmente, actualiza el
   test para reflejar el nuevo comportamiento esperado; si el cambio fue
   accidental, corrige el código, no el test.
7. Si el problema persiste, documentarlo en `PROGRESS.md` junto con el
   traceback relevante antes de continuar con la siguiente tarea.