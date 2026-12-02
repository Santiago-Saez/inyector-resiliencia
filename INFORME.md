# Informe: tres fallos de resiliencia descubiertos con el proxy

**Sistema bajo prueba**: servicio demo (`src/demo_service.py`, `127.0.0.1:8001`) +
cliente ingenuo (`src/demo_client.py`: timeout fijo 1 s, hasta 3 reintentos
inmediatos, sin `Idempotency-Key`, `json.loads` sin validar framing, sin deadline
global) a través del proxy (`127.0.0.1:8080`, admin en `:8081`).
**Metodología**: batería `run_experiments.py` (E0–E5), cada escenario con su
YAML bajo `scenarios/` y su **semilla** (re-ejecutable bit a bit vía
`POST /reseed`). El proxy registra por intento: fallo planeado, resultado,
`cliente_cerró`, y agrupa reintentos por `X-Request-ID` (detalles por escenario
en `reporte_*.md`, datos crudos en `resultados.json`).

| Esc. | Fallo inyectado | Cliente (ok/fail, reintentos, timeouts) | Proxy (intentos/lógicas) |
|---|---|---|---|
| E0 | ninguno (control) | 12/0, 0 ret, 0 to (0,11 s) | 12/12 |
| E1 | latencia U(200,1500) ms, timeout cliente 1 s | 20/0, **5 ret, 6 to** (16,6 s) | **26/20** |
| E2 | 30 % 503 en `POST /orders` | 20/0, **10 ret** (0,47 s) | **34/20**, 14×503 |
| E3 | 25 % corte + 25 % truncado en `/data` | **16/4**, 4 ret | 28/20: 8 trunc, 4 cortes |
| E4 | grifo 4 KB/s → **1 KB/s en caliente** | 8/0, 0 ret, **0 to** (10,9 s + **44,4 s**) | 7/7* |
| E5 | 50 % corte en `POST /orders` | 11/1, 4 ret | 19/12: 7 cortes, **18 pedidos creados** |

\* En E4 el proxy registró 7 de 8 intentos: el último hilo estrangulado registró
su evento después de leer el informe (carrera del harness; el evento rezagado
aparece en `reporte_duplicados.md`, seq 8 `GET /medium`). No afecta a las
conclusiones. E5 muestra 13 huellas por ese rezagado; las lógicas reales son 12.

---

## Fallo 1 (grave): reintento ciego de POST no idempotente → pedidos duplicados

**Evidencia (E5, semilla 11)**. Con 50 % de cortes *después* de que el backend
respondiera (el pedido ya existe cuando el proxy tira el RST), 12 `POST /orders`
lógicos produjeron **18 pedidos (+50 %)**. Secuencia típica del informe
(`id:1b7e14ff`): intento 1 → `aborted_mid_response`, reintento → `forwarded_ok`;
el cliente ve *un* éxito y el negocio ve *dos* cargos. Peor: `id:b0f79e39`
sufrió 3 cortes seguidos → el cliente reporta **fallo definitivo habiendo creado
3 pedidos**. E2 es la antesala: 30 % de 503 → **34 intentos contra el backend
para 20 órdenes (+70 % de carga)** y 10 lógicas reintentadas; aquí no hubo
duplicados solo porque el 503 inyectado no llega al backend — con un fallo
post-escritura real (como E5) cada reintento duplica.

**Causa en el cliente**: reintenta cualquier error en `POST` sin
`Idempotency-Key` y sin backoff; el servidor no la soporta (bug intencional del
demo, fiel a muchas APIs reales).

**Remedio**: `Idempotency-Key` por operación (reutilizada en reintentos) +
almacén de claves en el servidor; reintentar 503/429 con backoff exponencial +
jitter y respetar `Retry-After`; no reintentar 500 opacos en escrituras.

## Fallo 2: timeout fijo bajo la cola de latencia → tormenta de reintentos

**Evidencia (E1, semilla 7)**. Latencia uniforme 200–1500 ms contra timeout de
1 s: **6 timeouts → 5 lógicas reintentadas → 26 peticiones al backend para 20
lógicas (+30 %)** y 16,6 s para 20 `GET`. El reintento es inmediato (sin
backoff), así que cada pico de p99 se convierte en pico de carga: el remedio del
cliente empeora la enfermedad del servidor. El proxy además muestra
`cliente_cerró=no` con `forwarded_ok`: el backend hizo el trabajo y la primera
respuesta se desperdició.

**Causa**: timeout único y fijo (1 s) por debajo de la cola; sin distinción
entre timeout de conexión y de lectura, sin deadline global.

**Remedio**: timeout ≥ p99 medido + deadline global por operación; backoff
exponencial con jitter;hedged requests o circuit breaker si el p99 se degrada.

## Fallo 3: framing no validado + timeout por operación inútil ante trickle

**Evidencia (E3, semilla 99; E4, semilla 2026)**. Dos caras del mismo defecto:
- E3: 8 respuestas truncadas (`Content-Length` declara N, llegan ~500 B) y
  4 RST a mitad de cuerpo → el cliente solo recupera 16/20; **4 lógicas fallan
  de forma definitiva** (`JSONDecodeError`/`IncompleteRead` también en el
  reintento) y los 8 truncados cuentan como reintentos desperdiciados. Nunca
  verifica que los bytes recibidos cuadren con `Content-Length`.
- E4: con el grifo a 1 KB/s (cambiado **en caliente** vía `POST /config`,
  E4 lo demuestra en marcha), 4 peticiones de ~10 KB tardan **44,4 s** con
  `timeout=3 s` **sin que salte ni un solo timeout**: como los bytes no dejan de
  fluir, el timeout por `recv()` nunca se cumple. Todo acaba "ok" con latencia
  ×40 y el cliente bloquea el hilo 11 s por petición.

**Causa**: `timeout` = timeout por operación de socket, no deadline; sin
verificación de `Content-Length`, sin clasificación de errores en
reintentables/no-reintentables.

**Remedio**: deadline global (p. ej. `deadline = min(timeout, restante)`);
verificar `len(cuerpo) == Content-Length` y tratar el descuadre como error
reintentable; excepciones tipadas (`TruncatedBody`, `AbortMidResponse`) en vez
de un `except Exception` genérico; lectura con límite de tamaño.

---

## Reproducción

```bash
pip install pyyaml --break-system-packages
python3 run_experiments.py          # E0..E5, deja resultados.json + reporte_*.md
# o manual:
python3 src/demo_service.py 8001 &  cd src && python3 -m inyector.proxy -c ../scenarios/duplicados.yaml
python3 src/demo_client.py --base http://127.0.0.1:8080 --mode orders --n 12 --timeout 5 --retries 2
curl -s localhost:8081/report | python3 -m json.tool   # qué hizo el cliente ante cada fallo
```

Caliente: `curl -XPOST localhost:8081/config -d '{"faults":{"abort":{"enabled":true,"rate":0.5}}}'`,
`.../config/replace`, `.../config/reload`, `.../reseed -d '{"seed":11}'`; el
proxy también recarga el YAML solo (poll 0,5 s) y con `SIGHUP`.
