"""Contexto CATÁLOGO: productos, categorías y stock. Solo toca sus propias tablas.

Es el dueño del stock: pedidos lo descuenta y repone por HTTP (ADR 0003).
"""
from fastapi import APIRouter, HTTPException, Query

from app.db import Conexion
from app.modelos import Disponibilidad, MovimientoStock, Producto

router = APIRouter(prefix="/productos", tags=["catálogo"])

SQL_BASE = """
SELECT p.id, p.nombre, c.nombre AS categoria, p.precio, p.stock
FROM productos p JOIN categorias c ON c.id = p.categoria_id
WHERE p.activo = 1
"""
# Descuenta solo si alcanza: comprobar y restar es una sola operación atómica en SQLite
SQL_DESCONTAR = "UPDATE productos SET stock = stock - ? WHERE id = ? AND activo = 1 AND stock >= ?"
SQL_REPONER = "UPDATE productos SET stock = stock + ? WHERE id = ?"


@router.get("", response_model=list[Producto])
def listar_productos(con: Conexion, categoria: str | None = None):
    if categoria:
        filas = con.execute(SQL_BASE + " AND c.nombre = ? ORDER BY p.id", (categoria,)).fetchall()
    else:
        filas = con.execute(SQL_BASE + " ORDER BY p.id").fetchall()
    return [dict(f) for f in filas]


@router.get("/{producto_id}", response_model=Producto)
def obtener_producto(producto_id: int, con: Conexion):
    fila = con.execute(SQL_BASE + " AND p.id = ?", (producto_id,)).fetchone()
    if fila is None:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    return dict(fila)


@router.get("/{producto_id}/disponible", response_model=Disponibilidad)
def consultar_disponibilidad(producto_id: int, con: Conexion, cantidad: int = Query(gt=0)):
    """Indica si hay stock para `cantidad` unidades. Solo consulta: no reserva ni descuenta."""
    producto = obtener_producto(producto_id, con)  # 404 si no existe o está inactivo
    return {"disponible": producto["stock"] >= cantidad, "stock": producto["stock"]}


@router.post("/{producto_id}/descontar", response_model=Producto)
def descontar_stock(producto_id: int, mov: MovimientoStock, con: Conexion):
    with con:
        cur = con.execute(SQL_DESCONTAR, (mov.cantidad, producto_id, mov.cantidad))
    if cur.rowcount == 0:
        obtener_producto(producto_id, con)  # 404 si no existe
        raise HTTPException(status_code=409, detail=f"Stock insuficiente para producto {producto_id}")
    return obtener_producto(producto_id, con)


@router.post("/{producto_id}/reponer", response_model=Producto)
def reponer_stock(producto_id: int, mov: MovimientoStock, con: Conexion):
    """Devuelve unidades al stock. Pedidos lo usa para compensar un pedido que falló."""
    with con:
        cur = con.execute(SQL_REPONER, (mov.cantidad, producto_id))
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    return obtener_producto(producto_id, con)
