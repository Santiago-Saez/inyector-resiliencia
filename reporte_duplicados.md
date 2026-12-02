# E5 corte mid-respuesta 50% sobre POST /orders

Config: `duplicados.yaml` semilla=11

# Informe del proxy — comportamiento del cliente

- Intentos observados: **19**
- Peticiones lógicas (huella): **13**
- Reintentos detectados: **6** en **5** peticiones
- OK reenviados: 12, 5xx inyectados: 0, cortes: 7, truncados: 0, error backend: 0
- Desconexiones del cliente a mitad de respuesta (posible timeout del cliente): **0**

## Detalle por intento

| seq | huella | método ruta | fallo planeado | resultado | lat_iny_ms | cliente_cerró | backend_ms |
|---:|---|---|---|---|---:|:---:|---:|
| 1 | `id:1b7e14ff` | POST /orders | abort@100 | aborted_mid_response | 0 | no | 21 |
| 2 | `id:1b7e14ff` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 3 | `id:fa90f3a5` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 4 | `id:e918e538` | POST /orders | abort@100 | aborted_mid_response | 0 | no | 21 |
| 5 | `id:e918e538` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 6 | `id:9a3c86d4` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 7 | `id:6bb1d435` | POST /orders | abort@100 | aborted_mid_response | 0 | no | 21 |
| 8 | `id:8be76081` | GET /medium | bw=1024B/s | forwarded_ok | 0 | no | 2 |
| 8 | `id:6bb1d435` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 9 | `id:0c2bb649` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 10 | `id:d0a661cf` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 11 | `id:b0f79e39` | POST /orders | abort@100 | aborted_mid_response | 0 | no | 21 |
| 12 | `id:b0f79e39` | POST /orders | abort@100 | aborted_mid_response | 0 | no | 21 |
| 13 | `id:b0f79e39` | POST /orders | abort@100 | aborted_mid_response | 0 | no | 21 |
| 14 | `id:2514284f` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 15 | `id:1a1b3695` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 16 | `id:7cf83f32` | POST /orders | abort@100 | aborted_mid_response | 0 | no | 21 |
| 17 | `id:7cf83f32` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 18 | `id:e6117356` | POST /orders | — | forwarded_ok | 0 | no | 21 |

> Heurística: dos intentos con la misma huella (`X-Request-ID` o método+ruta+hash del cuerpo en < ventana) cuentan como reintento. `cliente_cerró=sí` = el cliente cerró el socket mientras aún enviábamos (timeout o cancelación del lado cliente).
