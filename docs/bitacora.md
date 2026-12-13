# Bitácora de evidencias · Anderson Yzarra

## Sesión 1 · 2026-11-16
- Captura: `poetry run python --version` y `poetry env info --path`

    ![alt text](capturas/sesion1-imagen1.png)

- Captura: el agente responde el comando de pruebas

    ![alt text](capturas/sesion1-imagen2.png)

- Captura: diagrama de contenedores renderizado

    ![alt text](capturas/sesion1-imagen3.png)

- Error que tuve y cómo lo resolví: Ninguno.
- Qué corregí de lo que propuso el agente: De momento nada.

## Preguntas de Poetry · 2026-11-16
- **(a) Versión de pytest:** `poetry show pytest` → **9.2.0**.
- **(b) Dependencias de ruff:** `poetry show ruff` → **ninguna**. Ruff es un binario
  escrito en Rust y no trae paquetes Python. Las 5 dependencias que muestra
  `poetry show --tree` son de pytest: colorama, iniconfig, packaging, pluggy, pygments.
- **(c) Ruta del entorno:** `poetry env info --path` →
  `C:\diploma-AI\modulo-2\ahya-cafe-dmc\.venv` (Python 3.14.11). Queda dentro del
  proyecto porque `poetry.toml` tiene `virtualenvs.in-project = true`.
- **(d) Borrar .venv y ejecutar `poetry install`:** Poetry crea un `.venv` nuevo en la misma carpeta e
  instala las mismas 7 versiones exactas de `poetry.lock`: colorama 0.4.6,
  iniconfig 2.3.1, packaging 26.4, pluggy 1.7.0, pygments 2.21.0, pytest 9.2.0 y
  ruff 0.17.7. No instala el proyecto mismo (`package-mode = false`).

## Sesión 2 · 2026-11-18

### Riesgos aceptados en el MVP (revisión de `app/pedidos.py` y `app/catalogo.py`)
- **Pedidos simultáneos** (`pedidos.py:17-35`): el stock se valida fuera de la
  transacción. Con 20 pedidos simultáneos hubo 1 éxito, 2 respuestas 409 y 17 errores
  500. El stock quedó correcto (5) gracias a `CHECK (stock >= 0)`. Se acepta porque
  hay un solo cajero por laptop. Reevaluar si hay varios puntos de venta.
  **Corregido más adelante en esta sesión** (ver "Corrección: los 500 con pedidos simultáneos").
- **Sin autenticación** (`pedidos.py:11-12` y `40-43`): cualquiera crea pedidos para
  cualquier `cliente_id` y lee cualquier pedido por su número. Se acepta porque el
  sistema corre solo en local. Reevaluar antes de exponerlo en red.
- **Dinero en `float`** (`pedidos.py:14, 25`): puede haber errores de redondeo. Se
  mitiga con `round(total, 2)`. Reevaluar si aparecen descuadres en caja.

### Pendientes (no aceptables en el MVP) — resueltos en esta sesión
- Un producto repetido en el mismo pedido devuelve 500 en vez de 409 (`pedidos.py:23, 35`).
- `GET /pedidos/{id}` no tiene prueba (`pedidos.py:40`): incumple la regla de AGENTS.md.

### Códigos HTTP desde `/docs` (`POST /pedidos`)
| Código | Caso | Capa que respondió |
|---|---|---|
| **201** | 15 tortas (id 8) | **Mi código + la base**: `pedidos.py:10` guarda en una transacción |
| **404** | `producto_id: 999` | **Mi código**: `pedidos.py:21-22` |
| **409** | 10 tortas, más que el stock que quedó | **Mi código**: `pedidos.py:23-24`, antes de escribir |
| **422** | `cantidad: 0` | **FastAPI/Pydantic**: `Field(gt=0)` en `modelos.py:21` |

- Captura: 201 Created

    ![201 Created](capturas/sesion2-imagen1.png)

- Captura: 404 Not Found

    ![404 Not Found](capturas/sesion2-imagen2.png)

- Captura: 409 Conflict

    ![409 Conflict](capturas/sesion2-imagen3.png)

- Captura: 422 Unprocessable Content

    ![422 Unprocessable Content](capturas/sesion2-imagen4.png)

Lo que aprendí:
- El 422 no llega a mi función: con `cliente_id: 999` y `cantidad: 0` sigue siendo 422, no 404.
- El 409 de la torta necesita un pedido previo: su stock es 20 y Pydantic limita a 20 (`le=20`),
  así que pedir 21 da 422.
- La base no produjo ninguno: su `CHECK (stock >= 0)` solo actúa en los casos de 500 de la
  revisión de riesgos. **Corregido más abajo:** esos 500 no venían del `CHECK`.

### Corrección: los 500 con pedidos simultáneos

**Qué anoté mal.** Al inicio de esta sesión, en los riesgos, atribuí los 17 errores 500 con
pedidos simultáneos al `CHECK (stock >= 0)`. Al separar el catálogo como servicio (ADR 0003)
y repetir la prueba con procesos reales, apareció la causa principal: un bug de `app/db.py`.

**Causa real.** FastAPI abre la conexión SQLite en un hilo y ejecuta el endpoint en otro
(threadpool). Por defecto `sqlite3` no lo permite y lanza `ProgrammingError` ("SQLite objects
created in a thread can only be used in that same thread"). No dependía de los pedidos: 25 de
30 lecturas simultáneas a un endpoint de solo lectura también daban 500. Como esas peticiones
fallaban antes de escribir, el stock final correcto (5) no prueba que el `CHECK` haya actuado.

**Arreglo.** `sqlite3.connect(..., check_same_thread=False)` en `app/db.py`. Es seguro porque
cada conexión la usa una sola petición. Prueba: `test_conexion_usable_desde_otro_hilo`
(fallaba antes del arreglo). Ahora 30 lecturas simultáneas dan 30 respuestas 200.

**Estado del riesgo "Pedidos simultáneos".** El catálogo descuenta el stock con un único
`UPDATE ... WHERE stock >= ?` (ADR 0003). Con 20 pedidos simultáneos de 15 tortas: 1 respuesta
201, 19 respuestas 409, stock 5 y ningún 500.

**Pendientes de esta sesión, resueltos:**
- Producto repetido en el mismo pedido: ahora da 409 y repone lo descontado
  (`tests/test_servicios.py`).
- `GET /pedidos/{id}`: ya tiene pruebas, incluido el 404 (`tests/test_api.py`).

Las referencias a líneas de código de los riesgos corresponden al código antes de estos cambios.

### Evidencias · 2026-11-18

- **Base creada:** `crear_db.py --reset` recrea la base y carga 3 categorías, 8 productos,
  3 clientes, 4 pedidos y 6 líneas de detalle.

    ![Salida de crear_db.py](capturas/sesion2-imagen5.png)

- **Pedido creado (201) en `/docs`:** 15 tortas (id 8) para un cliente existente.

    ![201 Created](capturas/sesion2-imagen1.png)

- **Pedido rechazado (409) en `/docs`:** 10 tortas cuando solo quedaban 5 en stock.

    ![409 Conflict](capturas/sesion2-imagen3.png)

- **Pruebas:** 40 passed. La consigna esperaba 7; son más porque en esta sesión se agregaron
  pruebas de clientes, estados del pedido, catálogo como servicio y esquema.

    ![40 passed](capturas/sesion2-imagen6.png)

- **Pantalla Streamlit:** lista de productos con su stock, el formulario "Nuevo pedido" y
  "Mis pedidos" del cliente 3, que muestra su pedido de prueba (id 3, pendiente, total 11).
  Todo llega por HTTP desde la API; la pantalla no abre la base.

    ![Pantalla Streamlit](capturas/sesion2-imagen7.png)
