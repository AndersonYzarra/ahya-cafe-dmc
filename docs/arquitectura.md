# Arquitectura de CaféDMC

Diagramas C4 de los niveles 1 (contexto) y 2 (contenedores).
Las decisiones del stack se explican en [ADR 0001](adr/0001-stack.md).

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
