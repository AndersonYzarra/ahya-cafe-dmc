"""Servicio independiente de CATÁLOGO (ADR 0003). Solo incluye catalogo.router.

Ejecutar: poetry run uvicorn app.servicio_catalogo:app --port 8001
"""
from fastapi import FastAPI

from app import catalogo

app = FastAPI(title="CaféDMC · Catálogo", version="0.1.0")
app.include_router(catalogo.router)
