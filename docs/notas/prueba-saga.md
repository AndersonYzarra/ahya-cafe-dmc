# Búsqueda de "saga" en el proyecto

Encontrada con `buscar_texto("saga")` de cafe-archivos: 3 coincidencias, todas en las ADR.

- `docs/adr/0002-estilo-arquitectura.md:28`: el monolito modular guarda pedido y stock en una
  sola transacción ACID, "sin sagas ni compensaciones".
- `docs/adr/0002-estilo-arquitectura.md:39`: separar en microservicios exigiría varios procesos
  y bases por laptop, contratos HTTP entre servicios y sagas (por eso se descartó).
- `docs/adr/0003-catalogo-como-servicio.md:31`: al separar el catálogo, si algo falla después
  de descontar, pedidos compensa llamando a `reponer` por cada descuento ya hecho (patrón saga).

Conclusión: la saga aparece solo con el experimento de la ADR 0003. La ADR 0002 la evitaba
con una transacción única, y la propia ADR 0003 recomienda volver a ese enfoque para el MVP.
