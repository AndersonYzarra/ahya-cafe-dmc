# ADR 0003 — Catálogo como servicio independiente

- **Estado:** Propuesto (experimento). Modifica el [ADR 0002](0002-estilo-arquitectura.md).
- **Fecha:** 2026-11-18

## Contexto
El ADR 0002 eligió un monolito modular. Como ejercicio separamos el catálogo en su propio
proceso para medir el costo real de dar ese paso. Ninguna de las condiciones de revisión
del ADR 0002 se cumplía (equipo propio, escalado medido, producción).

## Decisión
- `app/servicio_catalogo.py`: una `FastAPI()` propia que solo incluye `catalogo.router`.
  Corre en el puerto 8001.
- **El catálogo es el único dueño del stock.** Expone `POST /productos/{id}/descontar` y
  `POST /productos/{id}/reponer`. Descontar es un único `UPDATE ... WHERE stock >= ?`:
  comprobar y restar ocurren en una sola operación atómica.
- `pedidos.py` obtiene precio y stock con `GET /productos/{id}` y descuenta por HTTP
  (`CAFE_CATALOGO`, por defecto `http://127.0.0.1:8001`). No tiene SQL sobre `productos`.

## El punto central: la transacción de stock
**Antes** había una sola transacción SQLite: se guardaban juntos el pedido, su detalle y
el descuento de stock, o no se guardaba nada.

**Ahora** son tres pasos en dos procesos, y cada uno confirma por su cuenta:

1. `GET /productos/{id}` en el catálogo: consulta, no escribe.
2. `POST /productos/{id}/descontar` en el catálogo: **confirma** el descuento.
3. `INSERT` del pedido y su detalle en pedidos: transacción local.

No hay transacción que abarque los pasos 2 y 3. Si algo falla después de descontar,
pedidos **compensa**: llama a `reponer` por cada descuento ya hecho (patrón *saga*).

| Falla | Resultado | ¿Consistente? |
|---|---|---|
| El segundo ítem no tiene stock (409) | Se repone el primero | ✅ (probado) |
| El catálogo está caído al consultar | 503 y no se escribe nada | ✅ (probado) |
| Falla el `INSERT` del pedido | Se repone todo | ✅ si el catálogo responde |
| El catálogo cae entre descontar y reponer | El stock queda descontado sin pedido; solo queda un log "Compensación fallida" | ❌ requiere arreglo manual |
| `descontar` da timeout pero el catálogo sí lo aplicó | Pedidos no sabe que se descontó y no lo repone | ❌ stock perdido |
| El proceso de pedidos muere entre los pasos 2 y 3 | Stock descontado sin pedido y sin log | ❌ stock perdido |

Además se pierde el **aislamiento**: entre los pasos 2 y 3, otros ven el stock ya
descontado de un pedido que todavía no existe (o que nunca existirá).

## Consecuencias
**(+) Ganamos**
- **No hay sobreventa con pedidos simultáneos.** Con 20 pedidos simultáneos de 15 tortas
  (stock 20), hubo 1 respuesta 201 y 19 respuestas 409, y el stock quedó en 5.
  Un producto repetido en un pedido ahora da 409, no 500.
  *Ojo:* esto se gana por el `UPDATE` condicional, no por separar procesos. Se habría
  conseguido igual en el monolito.
- **El límite entre contextos lo impone el proceso.** Pedidos ya no puede leer
  `productos`, lo que resuelve la diferencia con el ADR 0002.
- **El catálogo se puede desplegar y escalar por separado.** Si está caído, las lecturas
  de pedidos siguen funcionando (`GET /clientes/1/pedidos` → 200).

**(−) Perdimos**
- **Atomicidad y aislamiento**, como muestra la tabla de arriba.
- **Disponibilidad:** crear un pedido necesita los dos servicios. Si el catálogo cae, la
  respuesta es 503.
- **Latencia:** un pedido de N ítems hace 2N llamadas HTTP; antes no hacía ninguna.
- **Operación:** hay dos procesos por laptop, una variable de entorno más y pruebas más
  complejas (`conftest.py` reemplaza el cliente HTTP).
- **Contexto del agente:** para cambiar pedidos ahora hay que entender el contrato HTTP y
  la compensación.
- **Seguridad:** `descontar` y `reponer` están expuestos sin autenticación. Cualquiera
  puede alterar el stock.
- **No es independencia real de datos:** los dos servicios abren el mismo archivo SQLite,
  y `detalle_pedido.producto_id` sigue siendo una clave foránea hacia `productos`. Separar
  las bases rompería esa clave.

## Alternativas consideradas
- **Monolito modular con el `UPDATE` condicional:** `catalogo.descontar(con, ...)` dentro
  de la misma transacción de pedidos. Mantiene la atomicidad y también evita la
  sobreventa. **Es la opción recomendada para el MVP.**
- **Reservas en dos fases** (reservar, luego confirmar o vencer): resuelve los timeouts y
  las caídas a mitad de camino, pero exige estados de reserva y un proceso que libere las
  reservas vencidas.
- **Outbox o cola de mensajes:** da entrega garantizada de los eventos, pero es demasiada
  infraestructura para laptops sin Docker.

## Condición de revisión
Volver al monolito modular (ADR 0002) si este experimento no tiene un uso concreto antes
de exponer el sistema en red. Mantener el servicio solo si el catálogo necesita
desplegarse o escalar por separado. En ese caso, antes de producción hay que:
- implementar reservas con vencimiento,
- agregar autenticación entre servicios,
- crear un proceso que detecte stock descontado sin pedido.
