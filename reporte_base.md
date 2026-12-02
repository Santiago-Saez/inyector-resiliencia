# E0 control sin fallos

Config: `base.yaml` semilla=42

# Informe del proxy — comportamiento del cliente

- Intentos observados: **12**
- Peticiones lógicas (huella): **12**
- Reintentos detectados: **0** en **0** peticiones
- OK reenviados: 12, 5xx inyectados: 0, cortes: 0, truncados: 0, error backend: 0
- Desconexiones del cliente a mitad de respuesta (posible timeout del cliente): **0**

## Detalle por intento

| seq | huella | método ruta | fallo planeado | resultado | lat_iny_ms | cliente_cerró | backend_ms |
|---:|---|---|---|---|---:|:---:|---:|
| 1 | `id:993d219a` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 2 | `id:42448849` | GET /ok | — | forwarded_ok | 0 | no | 0 |
| 3 | `id:b924d0be` | GET /data | — | forwarded_ok | 0 | no | 2 |
| 4 | `id:ac2c96c9` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 5 | `id:21e50c10` | GET /ok | — | forwarded_ok | 0 | no | 0 |
| 6 | `id:1b7f0eb4` | GET /data | — | forwarded_ok | 0 | no | 1 |
| 7 | `id:d0ebc078` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 8 | `id:d0f7e1b7` | GET /ok | — | forwarded_ok | 0 | no | 0 |
| 9 | `id:6161d04f` | GET /data | — | forwarded_ok | 0 | no | 1 |
| 10 | `id:de03b05c` | POST /orders | — | forwarded_ok | 0 | no | 21 |
| 11 | `id:11f24cc3` | GET /ok | — | forwarded_ok | 0 | no | 0 |
| 12 | `id:50e583ae` | GET /data | — | forwarded_ok | 0 | no | 1 |

> Heurística: dos intentos con la misma huella (`X-Request-ID` o método+ruta+hash del cuerpo en < ventana) cuentan como reintento. `cliente_cerró=sí` = el cliente cerró el socket mientras aún enviábamos (timeout o cancelación del lado cliente).
