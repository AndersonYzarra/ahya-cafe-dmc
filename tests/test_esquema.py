"""Verifica con EXPLAIN QUERY PLAN que las consultas frecuentes usan índices (no SCAN)."""
import sqlite3

import pytest

from app.catalogo import SQL_BASE
from scripts.crear_db import crear


@pytest.fixture()
def con(tmp_path):
    conexion = sqlite3.connect(crear(tmp_path / "plan.db"))
    yield conexion
    conexion.close()


def _plan(con, sql, params) -> list[str]:
    return [fila[-1] for fila in con.execute("EXPLAIN QUERY PLAN " + sql, params).fetchall()]


def test_productos_por_categoria_usa_indice(con):
    plan = _plan(con, SQL_BASE + " AND c.nombre = ? ORDER BY p.id", ("Pastelería",))
    assert any("USING INDEX idx_productos_categoria" in paso for paso in plan), plan
    assert not any(paso.startswith("SCAN") for paso in plan), plan


def test_pedidos_por_estado_usa_indice(con):
    plan = _plan(con, "SELECT id, cliente_id, estado, total FROM pedidos WHERE estado = ?", ("pagado",))
    assert any("USING INDEX idx_pedidos_estado" in paso for paso in plan), plan
    assert not any(paso.startswith("SCAN") for paso in plan), plan
