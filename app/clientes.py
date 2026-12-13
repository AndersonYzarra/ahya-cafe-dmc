"""Clientes de la cafetería (contexto pedidos). Lee las tablas clientes y pedidos."""
from fastapi import APIRouter, HTTPException

from app.db import Conexion
from app.modelos import Cliente, Pedido

router = APIRouter(prefix="/clientes", tags=["clientes"])

SQL_CLIENTE = "SELECT id, nombre, email FROM clientes WHERE id = ?"
SQL_PEDIDOS_CLIENTE = (
    "SELECT id, cliente_id, estado, total FROM pedidos WHERE cliente_id = ? ORDER BY id DESC"
)


@router.get("/{cliente_id}", response_model=Cliente)
def obtener_cliente(cliente_id: int, con: Conexion):
    fila = con.execute(SQL_CLIENTE, (cliente_id,)).fetchone()
    if fila is None:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    return dict(fila)


@router.get("/{cliente_id}/pedidos", response_model=list[Pedido])
def pedidos_de_cliente(cliente_id: int, con: Conexion):
    """Pedidos del cliente, del más reciente al más antiguo. 404 si el cliente no existe."""
    obtener_cliente(cliente_id, con)
    filas = con.execute(SQL_PEDIDOS_CLIENTE, (cliente_id,)).fetchall()
    return [dict(f) for f in filas]
