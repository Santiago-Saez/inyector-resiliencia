"""Proxy TCP/HTTP de inyección de fallos, configurable en caliente."""
from __future__ import annotations

import argparse
import json
import signal
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse

from .config import HotConfig
from .faults import FaultDecider
from .reporter import Reporter, fingerprint

HOP_BY_HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
              "te", "trailer", "transfer-encoding", "upgrade"}


def recv_until(sock: socket.socket, delim: bytes, limit: int = 1 << 20,
               timeout: float = 10.0) -> bytes:
    sock.settimeout(timeout)
    buf = b""
    while delim not in buf:
        chunk = sock.recv(65536)
        if not chunk:
            break
        buf += chunk
        if len(buf) > limit:
            break
    return buf


def read_exact(sock: socket.socket, n: int, timeout: float = 10.0) -> bytes:
    sock.settimeout(timeout)
    out = b""
    while len(out) < n:
        chunk = sock.recv(min(65536, n - len(out)))
        if not chunk:
            break
        out += chunk
    return out


def parse_request(head: bytes):
    """Devuelve (método, path, versión, headers dict lowercase, bytes sobrantes)."""
    header_blob, _, rest = head.partition(b"\r\n\r\n")
    lines = header_blob.decode("iso-8859-1").split("\r\n")
    method, target, version = (lines[0].split() + ["", "", ""])[:3]
    hs: dict[str, str] = {}
    for ln in lines[1:]:
        if ":" in ln:
            k, v = ln.split(":", 1)
            hs[k.strip().lower()] = v.strip()
    # target puede ser absoluto (http://host/ruta) cuando el cliente usa el proxy
    if target.startswith("http://") or target.startswith("https://"):
        target = urlparse(target).path or "/"
        if urlparse(target).query:
            pass
    return method.upper(), target, version, hs, rest


def build_forward_request(method, path, headers: dict, body: bytes) -> bytes:
    lines = [f"{method} {path} HTTP/1.1"]
    for k, v in headers.items():
        if k in HOP_BY_HOP:
            continue
        if k == "content-length":
            continue
        # Reescribimos Host hacia el upstream en el proxy
        if k == "host":
            continue
        # canonicalizamos mínimamente
        lines.append(f"{'-'.join(p.capitalize() for p in k.split('-'))}: {v}")
    lines.append(f"Content-Length: {len(body)}")
    lines.append("Connection: close")
    lines.append("")
    lines.append("")
    return "\r\n".join(lines).encode("iso-8859-1") + body


class FaultProxy:
    def __init__(self, config_path: str):
        self.cfg = HotConfig(config_path)
        self.decider = FaultDecider(self.cfg.get().get("seed", 42))
        self._seed_seen = self.cfg.get().get("seed", 42)
        self.reporter = Reporter(
            self.cfg.get().get("retry_window_s", 10.0))
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []

    # ---- API caliente ----
    def current_config(self) -> dict:
        return self.cfg.get()

    def patch_config(self, patch: dict) -> dict:
        new = self.cfg.update(patch)
        self._sync_rng(new)
        return new

    def replace_config(self, full: dict) -> dict:
        new = self.cfg.replace(full)
        self._sync_rng(new)
        return new

    def _sync_rng(self, cfg: dict):
        seed = int(cfg.get("seed", 42))
        if seed != self._seed_seen:
            self.decider.seed(seed)
            self._seed_seen = seed
        self.reporter.retry_window_s = float(cfg.get("retry_window_s", 10.0))

    # ---- bucle principal ----
    def serve_forever(self):
        cfg = self.current_config()
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((cfg["listen_host"], cfg["listen_port"]))
        srv.listen(128)
        srv.settimeout(0.5)
        self._srv = srv
        admin = self._start_admin(cfg["admin_port"])
        print(f"[proxy] escuchando {cfg['listen_host']}:{cfg['listen_port']} "
              f"-> {cfg['upstream_host']}:{cfg['upstream_port']} "
              f"(admin :{cfg['admin_port']}) semilla={cfg['seed']}",
              flush=True)
        try:
            while not self._stop.is_set():
                # recarga de semilla si cambió el fichero
                fresh = self.cfg.get()
                self._sync_rng(fresh)
                try:
                    cli, addr = srv.accept()
                except socket.timeout:
                    continue
                t = threading.Thread(target=self.handle_client,
                                     args=(cli, addr), daemon=True)
                t.start()
                self._threads.append(t)
        finally:
            srv.close()
            admin.shutdown()

    def _start_admin(self, port: int) -> HTTPServer:
        proxy = self

        class Admin(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, obj, code=200):
                data = json.dumps(obj, indent=2).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                if self.path == "/config":
                    self._send(proxy.current_config())
                elif self.path == "/report":
                    self._send({"summary": proxy.reporter.summary(),
                                "events": proxy.reporter.events})
                elif self.path == "/report/reset":
                    proxy.reporter.reset()
                    self._send({"reset": True})
                elif self.path == "/report.md":
                    data = proxy.reporter.markdown().encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "text/markdown")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                else:
                    self._send({"error": "rutas: /config /report /report.md"}, 404)

            def do_POST(self):
                n = int(self.headers.get("Content-Length", 0) or 0)
                raw = self.rfile.read(n) if n else b"{}"
                try:
                    patch = json.loads(raw or b"{}")
                except Exception as e:
                    return self._send({"error": str(e)}, 400)
                if self.path == "/config":
                    self._send(proxy.patch_config(patch))
                elif self.path == "/config/replace":
                    self._send(proxy.replace_config(patch))
                elif self.path == "/config/reload":
                    self._send(proxy.cfg.reload())
                elif self.path == "/reseed":
                    seed = int(patch.get("seed", 42))
                    proxy.decider.seed(seed)
                    proxy._seed_seen = seed
                    self._send({"seed": seed})
                else:
                    self._send({"error": "rutas: /config /config/replace "
                                         "/config/reload /reseed"}, 404)

        httpd = HTTPServer(("127.0.0.1", port), Admin)
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        return httpd

    def stop(self):
        self._stop.set()
        try:
            self._srv.close()
        except Exception:
            pass

    # ---- por conexión ----
    def handle_client(self, cli: socket.socket, addr):
        t_start = time.time()
        cfg = self.current_config()
        self._sync_rng(cfg)
        req_id = None
        method = path = "?"
        outcome = "backend_error"
        plan = {}
        latency_applied = 0.0
        backend_ms = 0.0
        client_disconnected = False
        body = b""
        try:
            raw = recv_until(cli, b"\r\n\r\n")
            if not raw:
                cli.close()
                return
            method, path, _ver, headers, rest = parse_request(raw)
            req_id = headers.get("x-request-id")
            clen = int(headers.get("content-length", 0) or 0)
            need = clen - len(rest)
            body = rest + (read_exact(cli, need) if need > 0 else b"")
            fp = fingerprint(method, path, body, req_id)
            retries_before = self.reporter.prior_attempts_in_window(fp, t_start)

            plan = self.decider.decide(cfg)
            ev_base = dict(t_start=t_start, fingerprint=fp, method=method,
                           path=path, req_id=req_id, client=addr[0],
                           retries_before=int(retries_before),
                           plan_inject_error=plan["inject_error"],
                           plan_error_code=plan["error_code"],
                           plan_latency_ms=plan["latency_ms"],
                           plan_abort=plan["abort"],
                           plan_abort_after=plan["abort_after"],
                           plan_truncate=plan["truncate"],
                           plan_truncate_keep=plan["truncate_keep"],
                           plan_throttle_bps=plan["throttle_bps"])

            # 1) Tasa de errores 5xx
            if plan["inject_error"]:
                code = plan["error_code"]
                msg = {500: "Internal Server Error", 502: "Bad Gateway",
                       503: "Service Unavailable", 504: "Gateway Timeout"}.get(code, "Error")
                payload = (f'{{"error":"fault injected","code":{code},'
                           f'"seq":{plan["seq"]}}}').encode()
                resp = (f"HTTP/1.1 {code} {msg}\r\nContent-Type: application/json\r\n"
                        f"Content-Length: {len(payload)}\r\nConnection: close\r\n"
                        f"X-Fault: error-{code}\r\nX-Seq: {plan['seq']}\r\n\r\n").encode() + payload
                if plan["latency_ms"]:
                    time.sleep(plan["latency_ms"] / 1000.0)
                    latency_applied = plan["latency_ms"]
                try:
                    cli.sendall(resp)
                    outcome = "injected_5xx"
                except (BrokenPipeError, ConnectionResetError):
                    outcome = "injected_5xx"
                    client_disconnected = True
                self.reporter.record({**ev_base, "seq": plan["seq"], "outcome": outcome,
                                      "latency_applied_ms": latency_applied,
                                      "backend_ms": 0.0,
                                      "client_disconnected": client_disconnected})
                cli.close()
                return

            # 2) Reenvío al upstream
            up_host, up_port = cfg["upstream_host"], cfg["upstream_port"]
            fwd = build_forward_request(method, path, headers, body)
            # preservar X-Request-ID ya va en headers; añadimos X-Seq
            fwd = fwd.replace(b"Connection: close",
                              f"X-Seq: {plan['seq']}\r\nConnection: close".encode())
            # el Host debe apuntar al upstream
            fwd = fwd.replace(b"\r\n\r\n", f"\r\nHost: {up_host}:{up_port}\r\n\r\n".encode(), 1) \
                if b"Host:" not in fwd else fwd

            if plan["latency_ms"]:
                time.sleep(plan["latency_ms"] / 1000.0)
                latency_applied = plan["latency_ms"]

            t0 = time.time()
            up = socket.create_connection((up_host, up_port), timeout=10)
            try:
                up.sendall(fwd)
                up.settimeout(15)
                resp_head = recv_until(up, b"\r\n\r\n", timeout=15)
                if not resp_head:
                    raise ConnectionError("upstream vacío")
                hblob, _, rrest = resp_head.partition(b"\r\n\r\n")
                # longitud declarada
                declared = 0
                for ln in hblob.decode("iso-8859-1").split("\r\n")[1:]:
                    if ln.lower().startswith("content-length:"):
                        try:
                            declared = int(ln.split(":", 1)[1].strip())
                        except ValueError:
                            declared = 0
                rbody = rrest
                if declared > len(rrest):
                    rbody += read_exact(up, declared - len(rrest), timeout=15)
                backend_ms = (time.time() - t0) * 1000.0
                full = hblob + b"\r\nX-Seq: " + str(plan["seq"]).encode() + b"\r\nConnection: close\r\n\r\n" + rbody

                # 3) Truncado: declara N pero envía keep<N
                if plan["truncate"]:
                    keep = max(0, min(plan["truncate_keep"], len(rbody)))
                    new_head = self._rewrite_content_length(hblob, declared)
                    new_head += b"\r\nX-Fault: truncate\r\nX-Seq: " + str(plan["seq"]).encode() + b"\r\nConnection: close\r\n\r\n"
                    self._send_throttled(cli, new_head + rbody[:keep], plan["throttle_bps"])
                    outcome = "truncated"
                    # cerramos: el cliente verá menos bytes de los declarados
                    try:
                        cli.shutdown(socket.SHUT_RDWR)
                    except OSError:
                        pass
                    cli.close()
                    self.reporter.record({**ev_base, "seq": plan["seq"], "outcome": outcome,
                                          "latency_applied_ms": latency_applied,
                                          "backend_ms": backend_ms,
                                          "client_disconnected": False})
                    return

                # 4) Envío con posible corte a mitad + throttle
                try:
                    self._send_with_optional_abort(cli, full, plan)
                    outcome = "forwarded_ok" if not plan["abort"] else "aborted_mid_response"
                except (BrokenPipeError, ConnectionResetError):
                    client_disconnected = True
                    outcome = "aborted_mid_response" if plan["abort"] else outcome
                self.reporter.record({**ev_base, "seq": plan["seq"], "outcome": outcome,
                                      "latency_applied_ms": latency_applied,
                                      "backend_ms": backend_ms,
                                      "client_disconnected": client_disconnected})
            finally:
                try:
                    up.close()
                except OSError:
                    pass
            try:
                cli.close()
            except OSError:
                pass
        except Exception as e:
            try:
                self.reporter.record(dict(t_start=t_start, seq=plan.get("seq", -1),
                                          fingerprint=fingerprint(method, path, body, req_id),
                                          method=method, path=path, req_id=req_id,
                                          client=addr[0], retries_before=0,
                                          plan_inject_error=False, plan_error_code=None,
                                          plan_latency_ms=0, plan_abort=False,
                                          plan_abort_after=0, plan_truncate=False,
                                          plan_truncate_keep=0, plan_throttle_bps=0,
                                          outcome="backend_error",
                                          latency_applied_ms=latency_applied,
                                          backend_ms=backend_ms,
                                          client_disconnected=client_disconnected,
                                          note=str(e)[:200]))
            except Exception:
                pass
            try:
                cli.close()
            except OSError:
                pass

    @staticmethod
    def _rewrite_content_length(hblob: bytes, declared: int) -> bytes:
        # Mantenemos el Content-Length original para que el truncado sea visible.
        return hblob

    @staticmethod
    def _send_throttled(sock: socket.socket, data: bytes, bps: int):
        if not bps or bps <= 0:
            sock.sendall(data)
            return
        step = max(1, min(4096, bps // 10 or 1))
        for i in range(0, len(data), step):
            sock.sendall(data[i:i + step])
            time.sleep(len(data[i:i + step]) / float(bps))

    def _send_with_optional_abort(self, sock, data: bytes, plan: dict):
        bps = plan.get("throttle_bps") or 0
        if plan.get("abort"):
            cut = max(1, min(plan.get("abort_after", 100), len(data) - 1))
            head = data[:cut]
            if bps:
                self._send_throttled(sock, head, bps)
            else:
                sock.sendall(head)
            # Corte abrupto: SO_LINGER 0 => RST en Linux
            try:
                import struct
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER,
                                struct.pack("ii", 1, 0))
            except OSError:
                pass
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            sock.close()
            return
        self._send_throttled(sock, data, bps)


def main():
    ap = argparse.ArgumentParser(description="Proxy de inyección de fallos")
    ap.add_argument("-c", "--config", default="scenarios/base.yaml")
    args = ap.parse_args()
    proxy = FaultProxy(args.config)

    def on_hup(signum, frame):
        try:
            proxy.cfg.reload()
            print("[proxy] SIGHUP: configuración recargada", flush=True)
        except Exception as e:
            print(f"[proxy] SIGHUP falló: {e}", flush=True)

    signal.signal(signal.SIGHUP, on_hup)
    proxy.serve_forever()


if __name__ == "__main__":
    main()
