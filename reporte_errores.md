# E2 30% 503 sobre POST /orders (no idempotente)

Config: `errores.yaml` semilla=1234

# Informe del proxy — comportamiento del cliente

- Intentos observados: **34**
- Peticiones lógicas (huella): **20**
- Reintentos detectados: **14** en **10** peticiones
- OK reenviados: 20, 5xx inyectados: 14, cortes: 0, truncados: 0, error backend: 0
- Desconexiones del cliente a mitad de respuesta (posible timeout del cliente): **0**

## Detalle por intento

| seq | huella | método ruta | fallo planeado | resultado | lat_iny_ms | cliente_cerró | backend_ms |
|---:|---|---|---|---|---:|:---:|---:|
| 1 | `id:470f1e5f` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 2 | `id:536933ef` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 3 | `id:d682baa5` | POST /orders | 5xx=503 | injected_5xx | 0 | no | 0 |
| 4 | `id:d682baa5` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 5 | `id:31c0ddf6` | POST /orders | 5xx=503 | injected_5xx | 0 | no | 0 |
| 6 | `id:31c0ddf6` | POST /orders | 5xx=503 | injected_5xx | 0 | no | 0 |
| 7 | `id:31c0ddf6` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 8 | `id:bfe9ff09` | POST /orders | 5xx=503 | injected_5xx | 0 | no | 0 |
| 9 | `id:bfe9ff09` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 10 | `id:2fdf9fbd` | POST /orders | 5xx=503 | injected_5xx | 0 | no | 0 |
| 11 | `id:2fdf9fbd` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 12 | `id:8dd6f59c` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 13 | `id:31d91834` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 14 | `id:b99defdc` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 15 | `id:32312577` | POST /orders | 5xx=503 | injected_5xx | 0 | no | 0 |
| 16 | `id:32312577` | POST /orders | 5xx=503 | injected_5xx | 0 | no | 0 |
| 17 | `id:32312577` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 18 | `id:17f9da4f` | POST /orders | 5xx=503 | injected_5xx | 0 | no | 0 |
| 19 | `id:17f9da4f` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 20 | `id:d264b687` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 21 | `id:835eb17a` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 22 | `id:c24ec84a` | POST /orders | 5xx=503 | injected_5xx | 0 | no | 0 |
| 23 | `id:c24ec84a` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 24 | `id:dd18c8db` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 25 | `id:eab462c2` | POST /orders | 5xx=503 | injected_5xx | 0 | no | 0 |
| 26 | `id:eab462c2` | POST /orders | 5xx=503 | injected_5xx | 0 | no | 0 |
| 27 | `id:eab462c2` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 28 | `id:6a47dca0` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 29 | `id:1b448133` | POST /orders | 5xx=503 | injected_5xx | 0 | no | 0 |
| 30 | `id:1b448133` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 31 | `id:62d5c9cf` | POST /orders | 5xx=503 | injected_5xx | 0 | no | 0 |
| 32 | `id:62d5c9cf` | POST /orders | 5xx=503 | injected_5xx | 0 | no | 0 |
| 33 | `id:62d5c9cf` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 34 | `id:8485baa7` | POST /orders | — | forwarded_ok | 0 | no | 21 |

> Heurística: dos intentos con la misma huella (`X-Request-ID` o método+ruta+hash del cuerpo en < ventana) cuentan como reintento. `cliente_cerró=sí` = el cliente cerró el socket mientras aún enviábamos (timeout o cancelación del lado cliente).
