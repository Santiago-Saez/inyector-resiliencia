# Inyector de resiliencia — proxy TCP/HTTP de inyección de fallos

Proxy intermedio entre cliente y servicio que inyecta fallos reproducibles
y observa cómo reacciona el cliente (reintentos, timeouts, duplicados).

```
cliente  --->  proxy :8080  --(fallos)-->  servicio :8001
                  |
            admin :8081 (/config, /report)
```

## Puesta en marcha (2 min)

```bash
pip install pyyaml --break-system-packages   # o en un venv
python3 src/demo_service.py 8001 &           # backend demo
cd src && python3 -m inyector.proxy -c ../scenarios/base.yaml   # proxy
```

Tráfico y observación (en otras terminales):

```bash
python3 src/demo_client.py --base http://127.0.0.1:8080 --mode mixed --n 12
curl -s localhost:8081/report | python3 -m json.tool   # resumen + eventos
curl -s localhost:8081/report.md                        # tabla por intento
```

Batería completa E0–E5 con informe por escenario:

```bash
python3 run_experiments.py   # ~2 min; genera resultados.json + reporte_*.md
```

## Fallos soportados

| Fallo | Parámetros YAML | Efecto |
|---|---|---|
| Latencia | `distribution: fixed\|uniform\|normal\|exponential`, `fixed_ms/min_ms/max_ms/mean_ms/std_ms` | Duerme antes de reenviar |
| Tasa 5xx | `rate`, `codes` | Devuelve 500/502/503 sin tocar el backend |
| Corte mid-respuesta | `rate`, `after_bytes` | Envía N bytes y destroza el socket (RST) |
| Truncado | `rate`, `keep_bytes` | Declara `Content-Length: N` pero envía menos y cierra |
| Ancho de banda | `bytes_per_sec` | Envía a trozos con `sleep(tamaño/bps)` |

## Configuración en caliente (sin reiniciar)

```bash
curl -s -XPOST localhost:8081/config -d '{"faults":{"abort":{"enabled":true,"rate":0.5}}}'
# replace espera JSON: convertir el YAML primero
python3 -c "import json,yaml; print(json.dumps(yaml.safe_load(open('scenarios/base.yaml'))))" \
  | curl -s -XPOST localhost:8081/config/replace -d @-
curl -s -XPOST localhost:8081/reseed -d '{"seed":11}'   # reinicia la serie de fallos
```

Además el proxy vigila el YAML en disco (recarga a los ~0,5 s) y acepta `SIGHUP`.

## Reproducibilidad

Cada escenario fija `seed`. El proxy usa un `random.Random` dedicado con draws
en orden fijo por petición: misma semilla + misma secuencia = misma serie de
fallos. Ver `scenarios/`:

| Fichero | Escenario |
|---|---|
| `base.yaml` | E0 control sin fallos (semilla 42) |
| `latencia.yaml` | E1 latencia U(200,1500) ms (semilla 7) |
| `errores.yaml` | E2 30 % 503 en POST (semilla 1234) |
| `cortes.yaml` | E3 25 % cortes + 25 % truncados (semilla 99) |
| `bandwidth.yaml` | E4 grifo 4 KB/s (semilla 2026) |
| `duplicados.yaml` | E5 50 % cortes en POST (semilla 11) |

## Informe de comportamiento del cliente

Cada intento guarda: huella (`X-Request-ID` o método+ruta+hash), fallo
planeado, resultado, latencia inyectada, `backend_ms`, `cliente_cerró`.
**Reintento** = misma huella repetida dentro de `retry_window_s`.
**Timeout del cliente** ≈ `cliente_cerró=sí` (cerró el socket a mitad de envío).

## Resultados

Ver **`INFORME.md`**: tres fallos reales descubiertos contra el servicio demo
(duplicación de pedidos por reintento no idempotente, tormenta de reintentos por
timeout bajo la cola p99, y framing no validado + timeout por operación inútil
ante trickle), con números, causas y remedios.

## Estructura

```
src/inyector/proxy.py      proxy + admin API
src/inyector/config.py     YAML + recarga en caliente
src/inyector/faults.py     decisión de fallos con semilla
src/inyector/reporter.py   informe de reintentos/timeouts
src/demo_service.py        backend demo (intencionadamente ingenuo)
src/demo_client.py         cliente demo (timeout fijo, reintento ciego)
scenarios/*.yaml           escenarios reproducibles
run_experiments.py         batería E0–E5
INFORME.md                 los tres fallos descubiertos
resultados.json / reporte_*.md   salida de la última batería
```
