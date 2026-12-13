"""Fixtures compartidas. Usan una base temporal para no tocar data/cafe.db."""
import pytest
from fastapi.testclient import TestClient

from app import pedidos
from app.main import app
from app.servicio_catalogo import app as app_catalogo
from scripts.crear_db import crear


@pytest.fixture()
def base(tmp_path, monkeypatch):
    db = tmp_path / "test.db"
    monkeypatch.setenv("CAFE_DB", str(db))
    crear(db)
    return db


@pytest.fixture()
def catalogo(base):
    """Servicio de catálogo (puerto 8001 en producción), en memoria."""
    return TestClient(app_catalogo)


@pytest.fixture()
def cliente(catalogo):
    """API principal. Sus llamadas HTTP al catálogo van al servicio en memoria."""
    app.dependency_overrides[pedidos.get_catalogo] = lambda: catalogo
    yield TestClient(app)
    app.dependency_overrides.clear()
