# ADR 0002 — Estilo de arquitectura: monolito modular

- **Estado:** Propuesto. Modificado por el [ADR 0003](0003-catalogo-como-servicio.md) (catálogo como servicio, experimento).
- **Fecha:** 2026-11-16

## Contexto
CaféDMC tiene dos contextos de negocio: **catálogo** (productos, precios, stock) y
**pedidos** (cliente, ítems, estado). Hay que decidir si empieza como un monolito
modular o como microservicios. Factores:
- **Equipo:** pocos alumnos y un agente IA trabajando en el mismo repositorio.
- **Despliegue:** cada alumno lo corre en su laptop, sin Docker (ADR 0001).
- **Transacciones:** crear un pedido descuenta stock del catálogo; ambas cosas deben
  confirmarse o revertirse juntas.
- **Contexto del agente:** el agente debe entender y probar un cambio sin levantar ni
  leer varios servicios.

## Decisión
CaféDMC empieza como **monolito modular**: un solo proceso FastAPI y una sola base
SQLite, con un módulo por contexto (`app/catalogo/`, `app/pedidos/`).
- Cada módulo expone funciones públicas; el otro módulo no toca sus tablas directamente.
- Pedidos llama a catálogo (por ejemplo, para descontar stock) dentro de la misma
  transacción SQLite.
- Cada módulo tiene sus pruebas en `tests/catalogo/` y `tests/pedidos/`.

## Consecuencias
**(+)**
- Un proceso y un comando de pruebas: simple de correr en cualquier laptop.
- Pedido y stock se guardan en una sola transacción ACID, sin sagas ni compensaciones.
- El agente trabaja sobre un módulo acotado y ve todo el sistema en un solo repo.
- Refactorizar entre contextos es un cambio de código, no de contratos entre servicios.

**(−)**
- Los límites entre módulos dependen de disciplina y revisión, no de la red.
- No se puede desplegar ni escalar un contexto por separado.
- Un error grave en un módulo detiene toda la API.

## Alternativas consideradas
- **Microservicios (un proceso por contexto):** dan despliegue y escalado independientes,
  pero exigen varios procesos y bases por laptop, contratos HTTP entre servicios y sagas
  para mantener stock y pedido consistentes. Para un equipo pequeño es costo sin beneficio,
  y el agente necesitaría más contexto para cada cambio.
- **Monolito sin módulos (capas globales):** más rápido al inicio, pero mezcla catálogo y
  pedidos y hace más difícil separarlos después.

## Condición de revisión
Reevaluar esta decisión si pasa alguna de estas cosas:
- Un contexto pasa a tener un equipo propio que necesita desplegar con un ritmo distinto.
- Un contexto necesita escalar por separado y hay mediciones que lo demuestran.
- El sistema sale de las laptops a producción con varios usuarios (revisar también SQLite
  en el ADR 0001).
- Los límites entre módulos se rompen repetidamente (un módulo lee tablas de otro) y la
  revisión no alcanza para evitarlo.
- Un módulo crece tanto que el agente ya no puede cambiarlo y probarlo con su contexto.

Antes de pasar a microservicios, considerar separar primero las bases por módulo dentro
del monolito.
