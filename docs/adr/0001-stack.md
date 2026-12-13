# ADR 0001 — Stack tecnológico de CaféDMC

- **Estado:** Propuesto
- **Fecha:** 2026-12-13

## Contexto
- El equipo sabe Python.
- Cada alumno ejecuta el sistema en su laptop, sin Docker.
- Los agentes de IA deben poder leer, probar y modificar el sistema con comandos simples.

## Decisión
- **Python 3.11+** como lenguaje.
- **Poetry** (`package-mode = false`) para dependencias y entorno virtual.
- **FastAPI + Pydantic** para la API y la validación de datos.
- **SQLite** como base de datos (un archivo local, sin servidor).
- **Streamlit** para la pantalla de pedidos.
- **pytest** para pruebas y **ruff** para estilo.

## Consecuencias
**(+)**
- Todo corre con `poetry install`, sin servicios externos ni Docker.
- Un solo lenguaje para la API, la pantalla y las pruebas.
- Pydantic y los tipos hacen el código explícito y fácil de leer para agentes de IA.
- `poetry run pytest -q` y `poetry run ruff check .` dan una verificación rápida y repetible.

**(−)**
- SQLite soporta mal la escritura concurrente; no sirve para producción con muchos usuarios.
- FastAPI no trae ORM, autenticación ni panel de administración: hay que resolverlos aparte.
- Streamlit limita el diseño de la interfaz y no es adecuado para una aplicación web pública.
- Migrar a otra base de datos más adelante exige revisar el SQL escrito a mano.

## Alternativas consideradas
- **Django:** trae ORM, administración y autenticación, pero es más pesado, tiene más
  convenciones implícitas y es más difícil de entender rápido para alumnos y agentes.
  Para una API pequeña, FastAPI es más directo.
- **PostgreSQL:** es más robusto y soporta bien la concurrencia, pero exige instalar y
  configurar un servidor en cada laptop (o usar Docker), lo que choca con el contexto.
  Se puede reconsiderar si el sistema pasa a producción.
