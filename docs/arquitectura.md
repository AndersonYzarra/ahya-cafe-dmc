# Arquitectura de CaféDMC

Diagramas C4 de los niveles 1 (contexto), 2 (contenedores) y 3 (componentes de la API).
Decisiones: [ADR 0001 — stack](adr/0001-stack.md) y
[ADR 0002 — monolito modular](adr/0002-estilo-arquitectura.md).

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
        subgraph api["API FastAPI"]
            catalogo["Catálogo"]
            pedidos["Pedidos"]
        end
        db[("SQLite")]
        mcp["Servidores MCP"]
    end

    cliente -->|"Usa"| ui
    ui -->|"HTTP/JSON"| api
    catalogo -->|"SQL"| db
    pedidos -->|"SQL"| db
    agente -->|"MCP"| mcp
    mcp -.->|"Solo lectura"| db
    mcp -->|"Escrituras HTTP"| api
```

Reglas que muestra el diagrama:
- Solo la API escribe en SQLite. La pantalla no accede a la base.
- El agente IA lee SQLite por MCP en modo solo lectura y escribe a través de la API,
  así pasa por las mismas validaciones que un usuario.

## 3. Componentes de la API

```mermaid
flowchart LR
    ui["Pantalla<br/>Streamlit"]
    mcp["Servidores MCP"]
    db[("SQLite")]

    subgraph API["API FastAPI · app/"]
        main["main.py<br/>App y registro de routers"]
        catalogo["catalogo.py<br/>Router catálogo"]
        pedidos["pedidos.py<br/>Router pedidos"]
        modelos["modelos.py<br/>Modelos Pydantic"]
        dbpy["db.py<br/>Conexión y SQL"]
    end

    ui -->|"HTTP/JSON"| main
    mcp -->|"Escrituras HTTP"| main
    main -->|"Incluye router"| catalogo
    main -->|"Incluye router"| pedidos
    pedidos -->|"Descuenta stock"| catalogo
    catalogo -->|"Valida con"| modelos
    pedidos -->|"Valida con"| modelos
    catalogo -->|"Usa"| dbpy
    pedidos -->|"Usa"| dbpy
    dbpy -->|"SQL parametrizado"| db
```

| Componente | Responsabilidad |
|---|---|
| `main.py` | Crea la app FastAPI y registra los routers. No tiene lógica de negocio. |
| `catalogo.py` | Endpoints y reglas de productos, precios y stock. |
| `pedidos.py` | Endpoints y reglas de pedidos y sus estados. Usa catálogo para descontar stock. |
| `modelos.py` | Modelos Pydantic de entrada y salida. Valida datos, por ejemplo los estados válidos. |
| `db.py` | Única puerta a SQLite: conexión, transacciones y consultas parametrizadas. |

Cómo se conecta:
- Una petición entra por `main.py` y llega al router de su contexto.
- El router valida los datos con `modelos.py` y lee o escribe con `db.py`.
- Crear un pedido descuenta stock usando una función pública de `catalogo.py` dentro
  de la misma transacción de `db.py` (ADR 0002).
- Ningún componente fuera de `db.py` abre conexiones ni escribe SQL.
