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