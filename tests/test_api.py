"""Pruebas de la API. El fixture `cliente` está en conftest.py (base temporal)."""
import pytest


def test_salud(cliente):
    assert cliente.get("/salud").json() == {"estado": "ok"}


def test_listar_productos(cliente):
    r = cliente.get("/productos")
    assert r.status_code == 200
    assert len(r.json()) == 8


def test_filtrar_por_categoria(cliente):
    r = cliente.get("/productos", params={"categoria": "Pastelería"})
    assert {p["nombre"] for p in r.json()} == {"Croissant", "Torta de chocolate"}


def test_producto_inexistente(cliente):
    assert cliente.get("/productos/999").status_code == 404


def test_obtener_cliente(cliente):
    r = cliente.get("/clientes/1")
    assert r.status_code == 200
    assert r.json() == {"id": 1, "nombre": "Ana Torres", "email": "ana@ejemplo.com"}


def test_cliente_inexistente(cliente):
    r = cliente.get("/clientes/999")
    assert r.status_code == 404
    assert r.json()["detail"] == "Cliente no encontrado"


def test_crear_pedido_calcula_total(cliente):
    r = cliente.post("/pedidos", json={"cliente_id": 1, "items": [
        {"producto_id": 1, "cantidad": 2}, {"producto_id": 7, "cantidad": 1}]})
    assert r.status_code == 201
    assert r.json()["total"] == 20.5  # 2 x 7.0 + 1 x 6.5


def test_stock_insuficiente(cliente):
    # La torta (id 8) tiene 20 unidades en stock: 2 líneas de 15 superan el stock
    r = cliente.post("/pedidos", json={"cliente_id": 1, "items": [
        {"producto_id": 8, "cantidad": 15}]})
    assert r.status_code == 201
    r = cliente.post("/pedidos", json={"cliente_id": 1, "items": [
        {"producto_id": 8, "cantidad": 15}]})
    assert r.status_code == 409


def test_cantidad_maxima(cliente):
    r = cliente.post("/pedidos", json={"cliente_id": 1, "items": [{"producto_id": 1, "cantidad": 21}]})
    assert r.status_code == 422


# --- PATCH /pedidos/{id}/estado ------------------------------------------------

def _crear_pedido(cliente) -> int:
    r = cliente.post("/pedidos", json={"cliente_id": 1, "items": [{"producto_id": 1, "cantidad": 1}]})
    assert r.status_code == 201
    return r.json()["id"]


def _cambiar_estado(cliente, pedido_id: int, estado: str):
    return cliente.patch(f"/pedidos/{pedido_id}/estado", json={"estado": estado})


@pytest.mark.parametrize("camino", [
    ["pagado"],
    ["pagado", "entregado"],
    ["anulado"],
    ["pagado", "anulado"],
])
def test_transiciones_permitidas(cliente, camino):
    pedido_id = _crear_pedido(cliente)
    for estado in camino:
        r = _cambiar_estado(cliente, pedido_id, estado)
        assert r.status_code == 200, (estado, r.json())
        assert r.json()["estado"] == estado
    # El cambio queda guardado
    assert cliente.get(f"/pedidos/{pedido_id}").json()["estado"] == camino[-1]


@pytest.mark.parametrize("previos, destino", [
    ([], "entregado"),                      # no se puede entregar sin pagar
    ([], "pendiente"),                      # mismo estado
    (["pagado"], "pendiente"),              # no se vuelve atrás
    (["pagado"], "pagado"),                 # mismo estado
    (["pagado", "entregado"], "anulado"),   # entregado es final
    (["pagado", "entregado"], "pagado"),
    (["anulado"], "pagado"),                # anulado es final
    (["anulado"], "pendiente"),
])
def test_transiciones_prohibidas(cliente, previos, destino):
    pedido_id = _crear_pedido(cliente)
    for estado in previos:
        assert _cambiar_estado(cliente, pedido_id, estado).status_code == 200
    r = _cambiar_estado(cliente, pedido_id, destino)
    assert r.status_code == 409
    # El estado no cambia
    esperado = previos[-1] if previos else "pendiente"
    assert cliente.get(f"/pedidos/{pedido_id}").json()["estado"] == esperado


def test_cambiar_estado_pedido_inexistente(cliente):
    assert _cambiar_estado(cliente, 999, "pagado").status_code == 404


def test_cambiar_estado_invalido(cliente):
    pedido_id = _crear_pedido(cliente)
    assert _cambiar_estado(cliente, pedido_id, "cocinando").status_code == 422


def test_obtener_pedido_inexistente(cliente):
    assert cliente.get("/pedidos/999").status_code == 404


# --- GET /clientes/{id}/pedidos -------------------------------------------------

def test_pedidos_de_cliente(cliente):
    r = cliente.get("/clientes/1/pedidos")
    assert r.status_code == 200
    pedidos = r.json()
    # Datos de prueba: Ana tiene los pedidos 1 y 4; el más reciente va primero
    assert [p["id"] for p in pedidos] == [4, 1]
    assert all(p["cliente_id"] == 1 for p in pedidos)


def test_pedidos_de_cliente_incluye_pedido_nuevo(cliente):
    nuevo = _crear_pedido(cliente)
    assert cliente.get("/clientes/1/pedidos").json()[0]["id"] == nuevo
    # No aparece en los pedidos de otro cliente
    assert nuevo not in [p["id"] for p in cliente.get("/clientes/2/pedidos").json()]


def test_pedidos_de_cliente_inexistente(cliente):
    r = cliente.get("/clientes/999/pedidos")
    assert r.status_code == 404
    assert r.json()["detail"] == "Cliente no encontrado"


def test_conexion_usable_desde_otro_hilo(cliente):
    # Con uvicorn, FastAPI abre la conexión en un hilo y ejecuta el endpoint en otro.
    # Sin check_same_thread=False, sqlite3 lanza ProgrammingError y la API responde 500.
    import sqlite3
    import threading

    from app.db import get_conexion

    dependencia = get_conexion()
    con = next(dependencia)
    resultado = []

    def usar():
        try:
            resultado.append(con.execute("SELECT 1").fetchone()[0])
        except sqlite3.ProgrammingError as e:
            resultado.append(type(e).__name__)

    hilo = threading.Thread(target=usar)
    hilo.start()
    hilo.join()
    dependencia.close()
    assert resultado == [1]
