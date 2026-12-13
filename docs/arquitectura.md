# Arquitectura de CaféDMC

Diagramas C4 de los niveles 1 (contexto), 2 (contenedores) y 3 (componentes de la API).
Decisiones: [ADR 0001 — stack](adr/0001-stack.md),
[ADR 0002 — monolito modular](adr/0002-estilo-arquitectura.md) y
[ADR 0003 — catálogo como servicio](adr/0003-catalogo-como-servicio.md).

## 1. Contexto

```mermaid
flowchart LR
    cliente(["Cliente de la cafetería"])
    dev(["Desarrollador"])
    agente["Agente IA"]
    sistema["CaféDMC<br/>Sistema de pedidos"]

    cliente -->|"Consulta menú y pide"| sistema
    dev -->|"Da tareas"| agente
    dev -->|"Desarrolla y prueba"| sistema
    agente -->|"Lee, prueba y modifica"| sistema
```

## 2. Contenedores

```mermaid
flowchart LR
    cliente(["Cliente"])
    agente["Agente IA"]

    subgraph cafedmc["CaféDMC"]
        ui["Pantalla<br/>Streamlit"]
        api["API principal :8000<br/>pedidos, clientes"]
        svccat["Servicio catálogo :8001<br/>productos y stock"]
        db[("SQLite<br/>un solo archivo")]
        mcp["Servidores MCP<br/>(previsto)"]
    end

    cliente -->|"Usa"| ui
    ui -->|"HTTP/JSON"| api
    api -->|"HTTP: consultar,<br/>descontar, reponer"| svccat
    api -->|"SQL: clientes, pedidos"| db
    svccat -->|"SQL: productos, categorías"| db
    agente -->|"MCP"| mcp
    mcp -.->|"Solo lectura"| db
    mcp -->|"Escrituras HTTP"| api

    classDef previsto stroke-dasharray: 5 5
    class mcp previsto
```

Reglas que muestra el diagrama:
- Solo los servicios escriben en SQLite. La pantalla no accede a la base.
- Pedidos no toca la tabla `productos`: el stock lo descuenta y repone el servicio de
  catálogo (ADR 0003).
- Los dos servicios comparten el mismo archivo SQLite. No es una separación real de datos.
- El agente IA lee SQLite por MCP en modo solo lectura y escribe a través de la API,
  así pasa por las mismas validaciones que un usuario.
- Los servidores MCP están **previstos** (borde punteado): aún no existen en el código.
  La pantalla ya consume la API por HTTP (`ui/streamlit_app.py`).

## 3. Componentes

```mermaid
flowchart LR
    ui["Pantalla<br/>Streamlit"]
    mcp["Servidores MCP<br/>(previsto)"]
    db[("SQLite")]

    subgraph API["API principal :8000 · app/main.py"]
        main["main.py<br/>App y registro de routers"]
        clientes["clientes.py<br/>Router clientes"]
        pedidos["pedidos.py<br/>Router pedidos"]
    end

    subgraph CAT["Servicio catálogo :8001 · app/servicio_catalogo.py"]
        svc["servicio_catalogo.py<br/>App propia"]
        catalogo["catalogo.py<br/>Router catálogo"]
    end

    modelos["modelos.py<br/>Modelos Pydantic"]
    dbpy["db.py<br/>Conexión por petición"]

    ui -->|"HTTP/JSON"| main
    mcp -->|"Escrituras HTTP"| main
    main -->|"Incluye router"| clientes
    main -->|"Incluye router"| pedidos
    main -.->|"Incluye router<br/>(para la pantalla)"| catalogo
    svc -->|"Incluye router"| catalogo
    pedidos -->|"HTTP: GET producto,<br/>descontar, reponer"| svc
    clientes -->|"Usa"| modelos
    pedidos -->|"Usa"| modelos
    catalogo -->|"Usa"| modelos
    clientes -->|"Pide conexión"| dbpy
    pedidos -->|"Pide conexión"| dbpy
    catalogo -->|"Pide conexión"| dbpy
    dbpy -->|"Abre conexión"| db
    clientes -->|"Lee clientes y pedidos"| db
    pedidos -->|"Lee clientes<br/>Escribe pedidos y detalle"| db
    catalogo -->|"Lee productos y categorías<br/>Descuenta y repone stock"| db

    classDef previsto stroke-dasharray: 5 5
    class mcp previsto
```

| Componente | Responsabilidad actual |
|---|---|
| `main.py` | API principal (:8000). Registra los routers de clientes, pedidos y catálogo, y expone `GET /salud`. |
| `servicio_catalogo.py` | Servicio de catálogo (:8001). Una `FastAPI()` propia que solo incluye `catalogo.router`. |
| `catalogo.py` | `GET /productos` (filtro por categoría), `GET /productos/{id}`, `POST /productos/{id}/descontar` (409 si no alcanza) y `POST /productos/{id}/reponer`. Es el único dueño del stock. |
| `clientes.py` | `GET /clientes/{id}` y `GET /clientes/{id}/pedidos` (del más reciente al más antiguo). Solo lee. Pertenece al contexto pedidos. |
| `pedidos.py` | `POST /pedidos`: consulta precio y stock al catálogo por HTTP, descuenta por HTTP, guarda el pedido y, si algo falla, repone lo descontado. También `GET /pedidos/{id}` y `PATCH /pedidos/{id}/estado` (solo las transiciones de `TRANSICIONES`). |
| `modelos.py` | Modelos Pydantic de entrada y salida. Valida al menos un ítem, cantidades de 1 a 20, cantidades de stock mayores que 0 y los 4 estados válidos (`EstadoPedido`). |
| `db.py` | Abre una conexión SQLite por petición (`check_same_thread=False`, porque FastAPI usa varios hilos), activa las claves foráneas y la cierra al final. Ruta configurable con `CAFE_DB`. |

Cómo se conecta:
- Una petición entra por `main.py` y llega al router de su contexto.
- FastAPI valida la entrada y la salida con `modelos.py`.
- Cada router recibe su conexión de `db.py` y escribe su propio SQL parametrizado.
- `POST /pedidos` **ya no es una sola transacción** (ADR 0003): primero descuenta en el
  catálogo y luego guarda el pedido. Si falla un paso, repone lo descontado (compensación).
- La API principal todavía incluye `catalogo.router` para que la pantalla liste productos
  en :8000. Por eso `descontar` y `reponer` también quedan expuestos en :8000.

### Diferencias con el ADR 0002
- Los módulos son archivos (`app/catalogo.py`), no carpetas (`app/catalogo/`).
- El catálogo corre como servicio aparte (ADR 0003). Pedidos ya no accede a `productos`.
- Las pruebas están por tema (`test_api.py`, `test_servicios.py`, `test_esquema.py`), no
  por contexto.
