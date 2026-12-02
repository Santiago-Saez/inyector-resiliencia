"""Servicio demo deliberadamente ingenuo (para que el proxy encuentre fallos reales)."""
from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

ORDERS: list[dict] = []
ORDER_SEQ = 0
LOCK = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, obj, code=200, extra=None):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Connection", "close")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/ok":
            self._send({"status": "ok", "ts": time.time()})
        elif self.path == "/slow":
            time.sleep(0.05)
            self._send({"status": "slow-ok"})
        elif self.path == "/data":
            # payload grande (~100 KB) para pruebas de ancho de banda / truncado
            self._send({"items": [{"i": i, "pad": "x" * 90} for i in range(1000)]})
        elif self.path == "/medium":
            # payload mediano (~10 KB) para pruebas de ancho de banda rápidas
            self._send({"items": [{"i": i, "pad": "x" * 90} for i in range(100)]})
        elif self.path == "/orders":
            with LOCK:
                self._send({"orders": list(ORDERS), "count": len(ORDERS)})
        else:
            self._send({"error": "not found"}, 404)

    def do_POST(self):
        global ORDER_SEQ
        n = int(self.headers.get("Content-Length", 0) or 0)
        raw = self.rfile.read(n) if n else b"{}"
        try:
            payload = json.loads(raw or b"{}")
        except Exception:
            return self._send({"error": "bad json"}, 400)
        if self.path == "/orders":
            # BUG INTENCIONAL 1: no soporta Idempotency-Key -> cada reintento duplica.
            with LOCK:
                ORDER_SEQ += 1
                order = {"id": ORDER_SEQ, "item": payload.get("item"),
                         "qty": payload.get("qty", 1)}
                ORDERS.append(order)
            # pequeña latencia de escritura
            time.sleep(0.02)
            self._send(order, 201)
        else:
            self._send({"error": "not found"}, 404)


def main(port: int = 8001):
    httpd = HTTPServer(("127.0.0.1", port), Handler)
    print(f"[backend] escuchando :{port}", flush=True)
    httpd.serve_forever()


if __name__ == "__main__":
    import sys
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 8001)
