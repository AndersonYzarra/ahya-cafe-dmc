"""Catálogo como servicio independiente (ADR 0003) y pedidos hablándole por HTTP."""
import httpx

from app import pedidos
from app.main import app


def _stock(catalogo, producto_id: int) -> int:
    return catalogo.get(f"/productos/{producto_id}").json()["stock"]


def _ids_pedidos(cliente, cliente_id: int = 1) -> list[int]:
    return [p["id"] for p in cliente.get(f"/clientes/{cliente_id}/pedidos").json()]


# --- Servicio de catálogo -------------------------------------------------------

def test_servicio_catalogo_solo_expone_catalogo(catalogo):
    assert catalogo.get("/productos").status_code == 200
    assert catalogo.get("/pedidos/1").status_code == 404
    assert catalogo.get("/clientes/1").status_code == 404


def test_descontar_stock(catalogo):
    r = catalogo.post("/productos/8/descontar", json={"cantidad": 5})
    assert r.status_code == 200
    assert r.json()["stock"] == 15
    assert _stock(catalogo, 8) == 15


def test_descontar_stock_insuficiente(catalogo):
    r = catalogo.post("/productos/8/descontar", json={"cantidad": 25})
    assert r.status_code == 409
    assert _stock(catalogo, 8) == 20


def test_descontar_producto_inexistente(catalogo):
    assert catalogo.post("/productos/999/descontar", json={"cantidad": 1}).status_code == 404


def test_descontar_cantidad_invalida(catalogo):
    assert catalogo.post("/productos/8/descontar", json={"cantidad": 0}).status_code == 422


def test_reponer_stock(catalogo):
    r = catalogo.post("/productos/8/reponer", json={"cantidad": 5})
    assert r.status_code == 200
    assert _stock(catalogo, 8) == 25


def test_reponer_producto_inexistente(catalogo):
    assert catalogo.post("/productos/999/reponer", json={"cantidad": 1}).status_code == 404


def test_disponible_con_stock_suficiente(catalogo):
    # Torta de chocolate (id 8) es el producto con menos stock: 20
    r = catalogo.get("/productos/8/disponible", params={"cantidad": 20})
    assert r.status_code == 200
    assert r.json() == {"disponible": True, "stock": 20}


def test_disponible_con_stock_insuficiente(catalogo):
    r = catalogo.get("/productos/8/disponible", params={"cantidad": 21})
    assert r.status_code == 200
    assert r.json() == {"disponible": False, "stock": 20}
    assert _stock(catalogo, 8) == 20  # consultar no descuenta


def test_disponible_producto_inexistente(catalogo):
    assert catalogo.get("/productos/999/disponible", params={"cantidad": 1}).status_code == 404


def test_disponible_cantidad_invalida_o_faltante(catalogo):
    assert catalogo.get("/productos/8/disponible", params={"cantidad": 0}).status_code == 422
    assert catalogo.get("/productos/8/disponible").status_code == 422


def test_disponible_tambien_en_api_principal(cliente):
    r = cliente.get("/productos/8/disponible", params={"cantidad": 5})
    assert r.status_code == 200
    assert r.json() == {"disponible": True, "stock": 20}


# --- Pedidos usa el catálogo por HTTP -----------------------------------------

def test_pedido_consulta_y_descuenta_por_http(cliente, catalogo):
    llamadas = []
    catalogo.event_hooks = {"request": [lambda req: llamadas.append(f"{req.method} {req.url.path}")],
                            "response": []}
    r = cliente.post("/pedidos", json={"cliente_id": 1, "items": [{"producto_id": 8, "cantidad": 3}]})
    assert r.status_code == 201
    assert llamadas == ["GET /productos/8", "POST /productos/8/descontar"]
    assert _stock(catalogo, 8) == 17


def test_producto_repetido_da_409_y_compensa(cliente, catalogo):
    # 15 + 15 > 20: el primer descuento se hace, el segundo falla y se repone el primero
    antes = _ids_pedidos(cliente)
    r = cliente.post("/pedidos", json={"cliente_id": 1, "items": [
        {"producto_id": 8, "cantidad": 15}, {"producto_id": 8, "cantidad": 15}]})
    assert r.status_code == 409
    assert _stock(catalogo, 8) == 20
    assert _ids_pedidos(cliente) == antes


def test_catalogo_caido_da_503_sin_crear_pedido(cliente):
    def caido(request):
        raise httpx.ConnectError("catálogo apagado", request=request)

    antes = _ids_pedidos(cliente)
    app.dependency_overrides[pedidos.get_catalogo] = lambda: httpx.Client(
        transport=httpx.MockTransport(caido), base_url="http://catalogo")
    r = cliente.post("/pedidos", json={"cliente_id": 1, "items": [{"producto_id": 1, "cantidad": 1}]})
    assert r.status_code == 503
    assert _ids_pedidos(cliente) == antes
