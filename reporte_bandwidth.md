# E4 ancho de banda 4KB/s + cambio en caliente a 1KB/s

Config: `bandwidth.yaml` semilla=2026

# Informe del proxy — comportamiento del cliente

- Intentos observados: **7**
- Peticiones lógicas (huella): **7**
- Reintentos detectados: **0** en **0** peticiones
- OK reenviados: 7, 5xx inyectados: 0, cortes: 0, truncados: 0, error backend: 0
- Desconexiones del cliente a mitad de respuesta (posible timeout del cliente): **0**

## Detalle por intento

| seq | huella | método ruta | fallo planeado | resultado | lat_iny_ms | cliente_cerró | backend_ms |
|---:|---|---|---|---|---:|:---:|---:|
| 1 | `id:9080434c` | GET /medium | bw=4096B/s | forwarded_ok | 0 | no | 1 |
| 2 | `id:3906f40a` | GET /medium | bw=4096B/s | forwarded_ok | 0 | no | 1 |
| 3 | `id:01615d5d` | GET /medium | bw=4096B/s | forwarded_ok | 0 | no | 2 |
| 4 | `id:5d256698` | GET /medium | bw=4096B/s | forwarded_ok | 0 | no | 1 |
| 5 | `id:6112ddef` | GET /medium | bw=1024B/s | forwarded_ok | 0 | no | 0 |
| 6 | `id:c82c63db` | GET /medium | bw=1024B/s | forwarded_ok | 0 | no | 1 |
| 7 | `id:ea8dded3` | GET /medium | bw=1024B/s | forwarded_ok | 0 | no | 2 |

> Heurística: dos intentos con la misma huella (`X-Request-ID` o método+ruta+hash del cuerpo en < ventana) cuentan como reintento. `cliente_cerró=sí` = el cliente cerró el socket mientras aún enviábamos (timeout o cancelación del lado cliente).
