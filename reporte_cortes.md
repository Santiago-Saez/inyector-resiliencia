# E3 cortes+truncados sobre /data

Config: `cortes.yaml` semilla=99

# Informe del proxy — comportamiento del cliente

- Intentos observados: **28**
- Peticiones lógicas (huella): **20**
- Reintentos detectados: **8** en **8** peticiones
- OK reenviados: 16, 5xx inyectados: 0, cortes: 4, truncados: 8, error backend: 0
- Desconexiones del cliente a mitad de respuesta (posible timeout del cliente): **0**

## Detalle por intento

| seq | huella | método ruta | fallo planeado | resultado | lat_iny_ms | cliente_cerró | backend_ms |
|---:|---|---|---|---|---:|:---:|---:|
| 1 | `id:553b35da` | GET /data | trunc<500 | truncated | 0 | no | 1 |
| 2 | `id:553b35da` | GET /data | abort@2000 | aborted_mid_response | 0 | no | 1 |
| 3 | `id:0962569c` | GET /data | — | forwarded_ok | 0 | no | 1 |
| 4 | `id:733fe30c` | GET /data | — | forwarded_ok | 0 | no | 1 |
| 5 | `id:b13bda4f` | GET /data | — | forwarded_ok | 0 | no | 1 |
| 6 | `id:b2a6bf9e` | GET /data | — | forwarded_ok | 0 | no | 1 |
| 7 | `id:5013a494` | GET /data | trunc<500 | truncated | 0 | no | 1 |
| 8 | `id:5013a494` | GET /data | — | forwarded_ok | 0 | no | 1 |
| 9 | `id:7cbf9860` | GET /data | — | forwarded_ok | 0 | no | 1 |
| 10 | `id:1e23e84e` | GET /data | abort@2000 | aborted_mid_response | 0 | no | 1 |
| 11 | `id:1e23e84e` | GET /data | — | forwarded_ok | 0 | no | 1 |
| 12 | `id:04607a7d` | GET /data | — | forwarded_ok | 0 | no | 1 |
| 13 | `id:40a1b5d9` | GET /data | — | forwarded_ok | 0 | no | 1 |
| 14 | `id:4192092a` | GET /data | — | forwarded_ok | 0 | no | 1 |
| 15 | `id:c275398a` | GET /data | abort@2000 | aborted_mid_response | 0 | no | 1 |
| 16 | `id:c275398a` | GET /data | — | forwarded_ok | 0 | no | 1 |
| 17 | `id:eb84025d` | GET /data | — | forwarded_ok | 0 | no | 1 |
| 18 | `id:940c61bc` | GET /data | — | forwarded_ok | 0 | no | 1 |
| 19 | `id:7ff627b7` | GET /data | trunc<500 | truncated | 0 | no | 1 |
| 20 | `id:7ff627b7` | GET /data | trunc<500 | truncated | 0 | no | 1 |
| 21 | `id:66a19cc4` | GET /data | — | forwarded_ok | 0 | no | 1 |
| 22 | `id:8b366486` | GET /data | — | forwarded_ok | 0 | no | 1 |
| 23 | `id:ac21e6b0` | GET /data | trunc<500 | truncated | 0 | no | 1 |
| 24 | `id:ac21e6b0` | GET /data | abort@2000 | aborted_mid_response | 0 | no | 2 |
| 25 | `id:5b2c063a` | GET /data | trunc<500 | truncated | 0 | no | 1 |
| 26 | `id:5b2c063a` | GET /data | trunc<500 | truncated | 0 | no | 1 |
| 27 | `id:eac100d5` | GET /data | trunc<500 | truncated | 0 | no | 1 |
| 28 | `id:eac100d5` | GET /data | — | forwarded_ok | 0 | no | 1 |

> Heurística: dos intentos con la misma huella (`X-Request-ID` o método+ruta+hash del cuerpo en < ventana) cuentan como reintento. `cliente_cerró=sí` = el cliente cerró el socket mientras aún enviábamos (timeout o cancelación del lado cliente).
