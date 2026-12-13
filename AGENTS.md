# AGENTS.md — CaféDMC

## 1. Qué es el sistema
Sistema de pedidos de una cafetería: API en FastAPI, pantalla en Streamlit y base SQLite.
Gestionado con Poetry en modo no-paquete (`package-mode = false`), Python >=3.11.

## 2. Comandos (siempre vía Poetry)
- Instalar dependencias: `poetry install`
- Pruebas: `poetry run pytest -q`
- Estilo: `poetry run ruff check .`
- Hooks: `poetry run pre-commit install` (una vez); todo el repo: `poetry run pre-commit run --all-files`

Aún no hay comandos para levantar la API ni Streamlit; no los inventes.
Agrégalos aquí cuando existan.

## 3. Arquitectura
- `app/`       — código de la aplicación (API FastAPI, lógica, pantalla Streamlit).
- `tests/`     — pruebas con pytest; reflejan la estructura de `app/`.
- `scripts/`   — utilidades de mantenimiento y carga de datos.
- `db/`        — esquema y migraciones SQL de SQLite (por crear).
- `docs/adr/`  — registros de decisiones de arquitectura (ADR).

## 4. Reglas
- Dependencias solo con `poetry add <paquete>` (desarrollo: `poetry add --group dev <paquete>`).
  Nunca edites a mano las dependencias en `pyproject.toml` ni uses `pip install`.
- SQL siempre parametrizado (`?` / parámetros con nombre). Prohibido formatear SQL
  con f-strings, `%` o concatenación.
- Cada endpoint nuevo o modificado lleva al menos una prueba en `tests/`.
- No leas, abras ni muestres `.env` ni nada dentro de `data/`.
- Antes de dar una tarea por terminada: `poetry run pytest -q` y `poetry run ruff check .`
  deben pasar sin errores.
- Todo commit pasa por pre-commit (ruff). Nunca uses `--no-verify`; si falla, corrige y reintenta.

## 5. Glosario
- **Cliente:** persona que hace pedidos en la cafetería.
- **Pedido:** solicitud de un cliente con uno o más ítems; siempre tiene un estado.
- **Ítem:** producto del catálogo, con su cantidad, dentro de un pedido.
- **Stock:** unidades disponibles de un producto del catálogo.
- **Estado del pedido:** solo `pendiente`, `pagado`, `entregado` o `anulado`; ningún otro valor es válido.
