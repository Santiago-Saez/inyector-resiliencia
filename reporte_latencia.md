# E1 latencia U(200,1500)ms, timeout cliente 1s

Config: `latencia.yaml` semilla=7

# Informe del proxy — comportamiento del cliente

- Intentos observados: **26**
- Peticiones lógicas (huella): **20**
- Reintentos detectados: **6** en **5** peticiones
- OK reenviados: 26, 5xx inyectados: 0, cortes: 0, truncados: 0, error backend: 0
- Desconexiones del cliente a mitad de respuesta (posible timeout del cliente): **0**

## Detalle por intento

| seq | huella | método ruta | fallo planeado | resultado | lat_iny_ms | cliente_cerró | backend_ms |
|---:|---|---|---|---|---:|:---:|---:|
| 1 | `id:64242de2` | GET /ok | lat=621ms | forwarded_ok | 621 | no | 1 |
| 2 | `id:b8d9ffa3` | GET /ok | lat=396ms | forwarded_ok | 396 | no | 1 |
| 3 | `id:775a5e09` | GET /ok | lat=1046ms | forwarded_ok | 1046 | no | 1 |
| 4 | `id:775a5e09` | GET /ok | lat=294ms | forwarded_ok | 294 | no | 0 |
| 5 | `id:127d8167` | GET /ok | lat=897ms | forwarded_ok | 897 | no | 0 |
| 6 | `id:3f543e8c` | GET /ok | lat=675ms | forwarded_ok | 675 | no | 1 |
| 7 | `id:f5f02e98` | GET /ok | lat=275ms | forwarded_ok | 275 | no | 1 |
| 8 | `id:adc3d48e` | GET /ok | lat=860ms | forwarded_ok | 860 | no | 1 |
| 9 | `id:5ff78b19` | GET /ok | lat=249ms | forwarded_ok | 249 | no | 1 |
| 10 | `id:cd924ad9` | GET /ok | lat=764ms | forwarded_ok | 764 | no | 1 |
| 11 | `id:d0ab3659` | GET /ok | lat=291ms | forwarded_ok | 291 | no | 1 |
| 12 | `id:dc1e5354` | GET /ok | lat=318ms | forwarded_ok | 318 | no | 2 |
| 13 | `id:74991876` | GET /ok | lat=752ms | forwarded_ok | 752 | no | 1 |
| 14 | `id:283d66c8` | GET /ok | lat=1275ms | forwarded_ok | 1275 | no | 1 |
| 15 | `id:283d66c8` | GET /ok | lat=361ms | forwarded_ok | 361 | no | 1 |
| 16 | `id:df1dcb82` | GET /ok | lat=490ms | forwarded_ok | 490 | no | 1 |
| 17 | `id:ba9d0988` | GET /ok | lat=1016ms | forwarded_ok | 1016 | no | 1 |
| 18 | `id:ba9d0988` | GET /ok | lat=1432ms | forwarded_ok | 1432 | no | 1 |
| 19 | `id:ba9d0988` | GET /ok | lat=950ms | forwarded_ok | 950 | no | 2 |
| 20 | `id:b3425ef8` | GET /ok | lat=716ms | forwarded_ok | 716 | no | 1 |
| 21 | `id:c0e08a38` | GET /ok | lat=1469ms | forwarded_ok | 1469 | no | 1 |
| 22 | `id:c0e08a38` | GET /ok | lat=261ms | forwarded_ok | 261 | no | 2 |
| 23 | `id:04ec2822` | GET /ok | lat=1316ms | forwarded_ok | 1316 | no | 1 |
| 24 | `id:04ec2822` | GET /ok | lat=576ms | forwarded_ok | 576 | no | 1 |
| 25 | `id:77eb88ba` | GET /ok | lat=388ms | forwarded_ok | 388 | no | 1 |
| 26 | `id:3cf7ed4a` | GET /ok | lat=353ms | forwarded_ok | 353 | no | 1 |

> Heurística: dos intentos con la misma huella (`X-Request-ID` o método+ruta+hash del cuerpo en < ventana) cuentan como reintento. `cliente_cerró=sí` = el cliente cerró el socket mientras aún enviábamos (timeout o cancelación del lado cliente).
