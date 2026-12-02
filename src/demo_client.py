"""Cliente demo ingenuo: timeout fijo, reintento inmediato sin backoff, sin idempotencia.

Representa el típico cliente que "funciona en happy path" pero falla ante fallos reales.
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.request
import uuid


class NaiveClient:
    def __init__(self, base: str, timeout: float = 1.0, retries: int = 3):
        self.base = base.rstrip("/")
        self.timeout = timeout
        self.retries = retries
        self.stats = {"ok": 0, "fail": 0, "retries": 0, "timeouts": 0, "crashes": 0}

    def _do(self, method: str, path: str, body: dict | None = None,
            req_id: str | None = None):
        # BUG: el mismo req_id se reutiliza en reintentos (bien para trazar),
        # pero NO se envía Idempotency-Key y el reintento es inmediato sin backoff.
        req_id = req_id or uuid.uuid4().hex[:8]
        data = json.dumps(body).encode() if body is not None else None
        last_err = None
        for attempt in range(self.retries + 1):
            req = urllib.request.Request(self.base + path, data=data, method=method)
            req.add_header("X-Request-ID", req_id)
            if data:
                req.add_header("Content-Type", "application/json")
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    raw = r.read()  # BUG: sin límite ni verificación de Content-Length
                    parsed = json.loads(raw)  # BUG: si viene truncado -> JSONDecodeError no manejado fuera
                    if attempt > 0:
                        self.stats["retries"] += 1
                    self.stats["ok"] += 1
                    return {"ok": True, "data": parsed, "attempts": attempt + 1,
                            "req_id": req_id}
            except Exception as e:
                last_err = e
                msg = str(e).lower()
                if "timed out" in msg or "timeout" in msg:
                    self.stats["timeouts"] += 1
                if attempt < self.retries:
                    # BUG: reintento inmediato, también ante POST no idempotente
                    # y también ante 5xx sin respetar Retry-After ni circuito.
                    continue
                self.stats["fail"] += 1
                return {"ok": False, "error": f"{type(e).__name__}: {e}",
                        "attempts": attempt + 1, "req_id": req_id}

    def get_ok(self, req_id=None):
        return self._do("GET", "/ok", None, req_id)

    def post_order(self, item="widget", qty=1, req_id=None):
        return self._do("POST", "/orders", {"item": item, "qty": qty}, req_id)

    def get_data(self, req_id=None):
        return self._do("GET", "/data", None, req_id)

    def get_medium(self, req_id=None):
        return self._do("GET", "/medium", None, req_id)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8080")
    ap.add_argument("--timeout", type=float, default=1.0)
    ap.add_argument("--retries", type=int, default=3)
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--mode", default="mixed", choices=["ok", "orders", "data", "medium", "mixed"])
    a = ap.parse_args()
    c = NaiveClient(a.base, a.timeout, a.retries)
    t0 = time.time()
    for i in range(a.n):
        if a.mode == "ok":
            c.get_ok()
        elif a.mode == "orders":
            c.post_order(item=f"item-{i}")
        elif a.mode == "data":
            c.get_data()
        elif a.mode == "medium":
            c.get_medium()
        else:
            if i % 3 == 0:
                c.post_order(item=f"item-{i}")
            elif i % 3 == 1:
                c.get_ok()
            else:
                c.get_data()
    dt = time.time() - t0
    print(json.dumps({"stats": c.stats, "elapsed_s": round(dt, 2),
                      "base": a.base, "timeout": a.timeout,
                      "retries": a.retries, "n": a.n, "mode": a.mode}, indent=2))


if __name__ == "__main__":
    main()
