"""Informe de comportamiento del cliente: reintentos y timeouts inferidos en el proxy."""
from __future__ import annotations

import hashlib
import threading
import time


def fingerprint(method: str, path: str, body: bytes, req_id: str | None) -> str:
    if req_id:
        return f"id:{req_id}"
    h = hashlib.sha256(body or b"").hexdigest()[:12]
    return f"{method} {path} #{h}"


class Reporter:
    def __init__(self, retry_window_s: float = 10.0):
        self.retry_window_s = retry_window_s
        self._lock = threading.Lock()
        self.events: list[dict] = []          # un evento por intento (conexión)
        self._by_fp: dict[str, list[dict]] = {}

    def record(self, ev: dict):
        with self._lock:
            self.events.append(ev)
            self._by_fp.setdefault(ev["fingerprint"], []).append(ev)

    def reset(self):
        with self._lock:
            self.events = []
            self._by_fp = {}

    def attempts_for(self, fp: str) -> int:
        with self._lock:
            return len(self._by_fp.get(fp, []))

    def prior_attempts_in_window(self, fp: str, now: float) -> int:
        with self._lock:
            lst = self._by_fp.get(fp, [])
            return sum(1 for e in lst if now - e["t_start"] <= self.retry_window_s)

    def summary(self) -> dict:
        with self._lock:
            events = list(self.events)
            by_fp = {k: list(v) for k, v in self._by_fp.items()}
        total = len(events)
        ok = sum(1 for e in events if e.get("outcome") == "forwarded_ok")
        injected_5xx = sum(1 for e in events if e.get("outcome") == "injected_5xx")
        aborted = sum(1 for e in events if e.get("outcome") == "aborted_mid_response")
        truncated = sum(1 for e in events if e.get("outcome") == "truncated")
        backend_err = sum(1 for e in events if e.get("outcome") == "backend_error")
        client_gone = sum(1 for e in events if e.get("client_disconnected"))
        groups = len(by_fp)
        retried_groups = sum(1 for v in by_fp.values() if len(v) > 1)
        retry_events = sum(len(v) - 1 for v in by_fp.values() if len(v) > 1)
        return {
            "total_attempts": total,
            "logical_requests": groups,
            "forwarded_ok": ok,
            "injected_5xx": injected_5xx,
            "aborted_mid_response": aborted,
            "truncated": truncated,
            "backend_error": backend_err,
            "client_disconnected": client_gone,
            "retried_logical_requests": retried_groups,
            "retry_events": retry_events,
        }

    def markdown(self) -> str:
        s = self.summary()
        lines = [
            "# Informe del proxy — comportamiento del cliente",
            "",
            f"- Intentos observados: **{s['total_attempts']}**",
            f"- Peticiones lógicas (huella): **{s['logical_requests']}**",
            f"- Reintentos detectados: **{s['retry_events']}** en "
            f"**{s['retried_logical_requests']}** peticiones",
            f"- OK reenviados: {s['forwarded_ok']}, 5xx inyectados: {s['injected_5xx']}, "
            f"cortes: {s['aborted_mid_response']}, truncados: {s['truncated']}, "
            f"error backend: {s['backend_error']}",
            f"- Desconexiones del cliente a mitad de respuesta "
            f"(posible timeout del cliente): **{s['client_disconnected']}**",
            "",
            "## Detalle por intento",
            "",
            "| seq | huella | método ruta | fallo planeado | resultado | "
            "lat_iny_ms | cliente_cerró | backend_ms |",
            "|---:|---|---|---|---|---:|:---:|---:|",
        ]
        with self._lock:
            evs = sorted(self.events, key=lambda e: e["seq"])
        for e in evs:
            plan = []
            if e.get("plan_inject_error"):
                plan.append(f"5xx={e.get('plan_error_code')}")
            if e.get("plan_latency_ms"):
                plan.append(f"lat={e['plan_latency_ms']:.0f}ms")
            if e.get("plan_abort"):
                plan.append(f"abort@{e.get('plan_abort_after')}")
            if e.get("plan_truncate"):
                plan.append(f"trunc<{e.get('plan_truncate_keep')}")
            if e.get("plan_throttle_bps"):
                plan.append(f"bw={e['plan_throttle_bps']}B/s")
            lines.append(
                f"| {e['seq']} | `{e['fingerprint'][:40]}` | {e['method']} {e['path']} "
                f"| {','.join(plan) or '—'} | {e['outcome']} "
                f"| {e.get('latency_applied_ms', 0):.0f} "
                f"| {'sí' if e.get('client_disconnected') else 'no'} "
                f"| {e.get('backend_ms', 0):.0f} |"
            )
        lines += [
            "",
            "> Heurística: dos intentos con la misma huella "
            "(`X-Request-ID` o método+ruta+hash del cuerpo en < ventana) "
            "cuentan como reintento. `cliente_cerró=sí` = el cliente cerró el "
            "socket mientras aún enviábamos (timeout o cancelación del lado cliente).",
        ]
        return "\n".join(lines) + "\n"
