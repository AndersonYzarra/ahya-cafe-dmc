"""Contexto PEDIDOS: crea pedidos validando stock y calculando el total.

Precio y stock vienen del servicio de catálogo por HTTP (ADR 0003): este módulo
no lee ni escribe la tabla productos.
"""
import logging
import os
from collections.abc import Iterator
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, HTTPException

from app.db import Conexion
from app.modelos import CambioEstado, Pedido, PedidoNuevo

router = APIRouter(prefix="/pedidos", tags=["pedidos"])
log = logging.getLogger(__name__)


def url_catalogo() -> str:
    """URL del servicio de catálogo; se cambia con la variable CAFE_CATALOGO."""
    return os.environ.get("CAFE_CATALOGO", "http://127.0.0.1:8001")


def get_catalogo() -> Iterator[httpx.Client]:
    """Dependencia de FastAPI: cliente HTTP del catálogo. Las pruebas la reemplazan."""
    with httpx.Client(base_url=url_catalogo(), timeout=5) as cliente:
        yield cliente


Catalogo = Annotated[httpx.Client, Depends(get_catalogo)]
CATALOGO_NO_DISPONIBLE = "Servicio de catálogo no disponible"

# Estados a los que se puede pasar desde cada estado. entregado y anulado son finales.
TRANSICIONES: dict[str, set[str]] = {
    "pendiente": {"pagado", "anulado"},
    "pagado": {"entregado", "anulado"},
    "entregado": set(),
    "anulado": set(),
}


@router.post("", response_model=Pedido, status_code=201)
def crear_pedido(datos: PedidoNuevo, con: Conexion, catalogo: Catalogo):
    if con.execute("SELECT 1 FROM clientes WHERE id = ?", (datos.cliente_id,)).fetchone() is None:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")

    # 1) Consultar precio y stock al catálogo (sin escribir nada todavía)
    total = 0.0
    lineas = []
    try:
        for item in datos.items:
            r = catalogo.get(f"/productos/{item.producto_id}")
            if r.status_code == 404:
                raise HTTPException(status_code=404, detail=f"Producto {item.producto_id} no existe")
            r.raise_for_status()
            prod = r.json()
            if prod["stock"] < item.cantidad:
                raise HTTPException(status_code=409, detail=f"Stock insuficiente para producto {item.producto_id}")
            total += prod["precio"] * item.cantidad
            lineas.append((item.producto_id, item.cantidad, prod["precio"]))
    except httpx.HTTPError as e:
        raise HTTPException(status_code=503, detail=CATALOGO_NO_DISPONIBLE) from e

    # 2) Descontar stock en el catálogo y 3) guardar el pedido aquí.
    #    Ya no es UNA transacción: si algo falla, se repone lo descontado (compensación).
    descontados: list[tuple[int, int]] = []
    try:
        for producto_id, cantidad, _ in lineas:
            r = catalogo.post(f"/productos/{producto_id}/descontar", json={"cantidad": cantidad})
            if r.status_code == 409:
                raise HTTPException(status_code=409, detail=f"Stock insuficiente para producto {producto_id}")
            r.raise_for_status()
            descontados.append((producto_id, cantidad))
        with con:  # transacción local: solo tablas de pedidos
            cur = con.execute("INSERT INTO pedidos(cliente_id, total) VALUES (?, ?)",
                              (datos.cliente_id, round(total, 2)))
            pedido_id = cur.lastrowid
            con.executemany(
                "INSERT INTO detalle_pedido(pedido_id, producto_id, cantidad, precio_unitario)"
                " VALUES (?,?,?,?)", [(pedido_id, p, c, precio) for p, c, precio in lineas])
    except Exception as e:
        _compensar(catalogo, descontados)
        if isinstance(e, httpx.HTTPError):
            raise HTTPException(status_code=503, detail=CATALOGO_NO_DISPONIBLE) from e
        raise
    return {"id": pedido_id, "cliente_id": datos.cliente_id, "estado": "pendiente",
            "total": round(total, 2)}


def _compensar(catalogo: httpx.Client, descontados: list[tuple[int, int]]) -> None:
    """Repone el stock ya descontado. Si el catálogo no responde, queda registrado en el log."""
    for producto_id, cantidad in descontados:
        try:
            catalogo.post(f"/productos/{producto_id}/reponer", json={"cantidad": cantidad}).raise_for_status()
        except httpx.HTTPError:
            log.error("Compensación fallida: reponer %s unidades del producto %s", cantidad, producto_id)


@router.get("/{pedido_id}", response_model=Pedido)
def obtener_pedido(pedido_id: int, con: Conexion):
    fila = con.execute("SELECT id, cliente_id, estado, total FROM pedidos WHERE id = ?",
                       (pedido_id,)).fetchone()
    if fila is None:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")
    return dict(fila)


@router.patch("/{pedido_id}/estado", response_model=Pedido)
def cambiar_estado(pedido_id: int, cambio: CambioEstado, con: Conexion):
    fila = con.execute("SELECT estado FROM pedidos WHERE id = ?", (pedido_id,)).fetchone()
    if fila is None:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")
    actual = fila["estado"]
    if cambio.estado not in TRANSICIONES[actual]:
        raise HTTPException(status_code=409, detail=f"Transición no permitida: {actual} -> {cambio.estado}")
    with con:
        # La condición "AND estado = ?" evita pisar un cambio hecho por otra petición
        cur = con.execute("UPDATE pedidos SET estado = ? WHERE id = ? AND estado = ?",
                          (cambio.estado, pedido_id, actual))
    if cur.rowcount == 0:
        raise HTTPException(status_code=409, detail="El pedido cambió de estado; vuelve a intentarlo")
    return obtener_pedido(pedido_id, con)
