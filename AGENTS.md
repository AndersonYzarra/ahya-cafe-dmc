# AGENTS.md — CaféDMC

## 1. Qué es el sistema
Sistema de pedidos de una cafetería: API en FastAPI, pantalla en Streamlit y base SQLite.
Gestionado con Poetry en modo no-paquete (`package-mode = false`), Python >=3.11.

## 2. Comandos (siempre vía Poetry)
- Instalar dependencias: `poetry install`
- Pruebas: `poetry run pytest -q`
- Estilo: `poetry run ruff check .`
- Hooks: `poetry run pre-commit install` (una vez); todo el repo: `poetry run pre-commit run --all-files`
- Base con datos de prueba: `poetry run python scripts/crear_db.py` (repetirlo actualiza el esquema; `--reset` la recrea)
- API (:8000): `poetry run uvicorn app.main:app --reload`; catálogo (:8001): `poetry run uvicorn app.servicio_catalogo:app --port 8001`
- Pantalla (con los dos servicios corriendo): `poetry run streamlit run ui/streamlit_app.py`

## 3. Arquitectura
- `app/`       — `main.py` (:8000) y `servicio_catalogo.py` (:8001); routers por contexto, `modelos.py`, `db.py`.
- `ui/`        — pantalla Streamlit (`streamlit_app.py`); solo consume la API por HTTP.
- `tests/`     — pruebas con pytest; fixtures en `conftest.py` (base temporal, catálogo en memoria).
- `scripts/`   — utilidades de mantenimiento y carga de datos.
- `db/`        — esquema SQL de SQLite (`schema.sql`); `scripts/crear_db.py` lo aplica.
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

## 6. Herramientas MCP
- cafe-archivos: lee archivos del proyecto (sin .env/.git/data). Su única escritura es
  `guardar_nota`, que solo crea notas nuevas en `docs/notas/`.
- Probar sin agente: `poetry run python scripts/probar_mcp.py mcp_servers/fs_server.py`
- Regenerar configuración: `poetry run python scripts/configurar_mcp.py`
- cafe-db: consultas SELECT (máx. 50 filas), esquema en esquema://cafe, crear_pedido vía API (requiere uvicorn). Todo queda en logs/auditoria.jsonl.
- cafe-contexto: buscar_codigo(consulta) busca por significado en código y docs.
  Úsalo ANTES de modificar algo que no sabes dónde está.
- Reindexar tras cambios: `poetry run python rag/indexar.py`