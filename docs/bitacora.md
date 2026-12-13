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
- **Sin autenticación** (`pedidos.py:11-12` y `40-43`): cualquiera crea pedidos para
  cualquier `cliente_id` y lee cualquier pedido por su número. Se acepta porque el
  sistema corre solo en local. Reevaluar antes de exponerlo en red.
- **Dinero en `float`** (`pedidos.py:14, 25`): puede haber errores de redondeo. Se
  mitiga con `round(total, 2)`. Reevaluar si aparecen descuadres en caja.

### Pendientes (no aceptables en el MVP)
- Un producto repetido en el mismo pedido devuelve 500 en vez de 409 (`pedidos.py:23, 35`).
- `GET /pedidos/{id}` no tiene prueba (`pedidos.py:40`): incumple la regla de AGENTS.md.
