"""Orquesta los experimentos: backend + proxy + cliente, recoge el informe del proxy."""
from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.request

import os
ROOT = os.path.dirname(os.path.abspath(__file__))
BACKEND_PORT = 8001
PROXY_PORT = 8080
ADMIN_PORT = 8081


def wait_http(url: str, timeout: float = 15.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            with urllib.request.urlopen(url, timeout=1) as r:
                r.read(16)
            return True
        except Exception:
            time.sleep(0.2)
    raise RuntimeError(f"sin respuesta de {url}")


def admin_get(path: str):
    with urllib.request.urlopen(f"http://127.0.0.1:{ADMIN_PORT}{path}",
                                timeout=5) as r:
        ct = r.headers.get("Content-Type", "")
        body = r.read()
    if "json" in ct:
        return json.loads(body)
    return body.decode()


def admin_post(path: str, obj: dict):
    data = json.dumps(obj).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{ADMIN_PORT}{path}",
                                 data=data, method="POST",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read())


def run_client(mode: str, n: int, timeout: float, retries: int) -> dict:
    p = subprocess.run(
        [sys.executable, f"{ROOT}/src/demo_client.py", "--base",
         f"http://127.0.0.1:{PROXY_PORT}", "--mode", mode, "--n", str(n),
         "--timeout", str(timeout), "--retries", str(retries)],
        capture_output=True, text=True, timeout=180)
    print(p.stdout[-2000:])
    if p.returncode != 0:
        print(p.stderr[-2000:])
        raise RuntimeError("cliente falló")
    return json.loads(p.stdout)


import yaml
def load_scenario(cfg: str) -> dict:
    with open(f"{ROOT}/scenarios/{cfg}") as f:
        return yaml.safe_load(f)


def backend_order_count() -> int:
    with urllib.request.urlopen(f"http://127.0.0.1:{BACKEND_PORT}/orders",
                                timeout=5) as r:
        return json.loads(r.read())["count"]


def scenario(name: str, cfg: str, mode: str, n: int, timeout: float = 1.0,
             retries: int = 3, hot_patch: dict | None = None) -> dict:
    print(f"\n===== {name} ({cfg} | mode={mode} n={n}) =====")
    sc = load_scenario(cfg)
    admin_post("/config/replace", sc)
    # reseed explícito para reproducibilidad (misma semilla => misma serie)
    seed = sc["seed"]
    admin_post("/reseed", {"seed": seed})
    admin_get("/report/reset")  # informe limpio por escenario
    before = backend_order_count() if "order" in mode or mode == "mixed" else None
    if hot_patch:
        mid = n // 2
        # lanzamos la mitad, parcheamos en caliente, lanzamos el resto
        c1 = run_client(mode, mid, timeout, retries)
        print(f"[caliente] PATCH {hot_patch}")
        admin_post("/config", hot_patch)
        time.sleep(0.3)
        c2 = run_client(mode, n - mid, timeout, retries)
        client = {"ok": c1["stats"]["ok"] + c2["stats"]["ok"],
                  "fail": c1["stats"]["fail"] + c2["stats"]["fail"],
                  "retries": c1["stats"]["retries"] + c2["stats"]["retries"],
                  "timeouts": c1["stats"]["timeouts"] + c2["stats"]["timeouts"],
                  "crashes": c1["stats"]["crashes"] + c2["stats"]["crashes"]}
        client = {"stats": client}
    else:
        client = run_client(mode, n, timeout, retries)
    rep = admin_get("/report")
    after = backend_order_count() if before is not None else None
    rep_md = admin_get("/report.md")
    with open(f"{ROOT}/reporte_{cfg.replace('.yaml', '')}.md", "w") as f:
        f.write(f"# {name}\n\nConfig: `{cfg}` semilla={sc['seed']}\n\n" + rep_md)
    return {"name": name, "cfg": cfg, "client": client,
            "proxy_summary": rep["summary"], "proxy_events": rep["events"],
            "orders_before": before, "orders_after": after,
            "orders_created": (after - before) if before is not None else None}


def main():
    backend = subprocess.Popen([sys.executable, f"{ROOT}/src/demo_service.py",
                                str(BACKEND_PORT)])
    proxy = None
    results = []
    try:
        wait_http(f"http://127.0.0.1:{BACKEND_PORT}/ok")
        proxy = subprocess.Popen(
            [sys.executable, "-m", "inyector.proxy", "-c",
             f"{ROOT}/scenarios/base.yaml"],
            cwd=f"{ROOT}/src")
        wait_http(f"http://127.0.0.1:{ADMIN_PORT}/config")

        results.append(scenario("E0 control sin fallos", "base.yaml", "mixed", 12))
        results.append(scenario("E1 latencia U(200,1500)ms, timeout cliente 1s",
                                "latencia.yaml", "ok", 20, timeout=1.0, retries=2))
        results.append(scenario("E2 30% 503 sobre POST /orders (no idempotente)",
                                "errores.yaml", "orders", 20, timeout=2.0, retries=2))
        results.append(scenario("E3 cortes+truncados sobre /data",
                                "cortes.yaml", "data", 20, timeout=5.0, retries=1))
        results.append(scenario("E4 ancho de banda 4KB/s + cambio en caliente a 1KB/s",
                                "bandwidth.yaml", "medium", 8, timeout=3.0, retries=1,
                                hot_patch={"faults": {"bandwidth": {"bytes_per_sec": 1024}}}))
        results.append(scenario("E5 corte mid-respuesta 50% sobre POST /orders",
                                "duplicados.yaml", "orders", 12, timeout=5.0, retries=2))

        md = admin_get("/report.md")
        with open(f"{ROOT}/reporte_proxy.md", "w") as f:
            f.write(md)
        with open(f"{ROOT}/resultados.json", "w") as f:
            json.dump(results, f, indent=2)
        print("\n===== RESUMEN =====")
        for r in results:
            print(f"- {r['name']}: cliente={r['client']['stats']} "
                  f"proxy={r['proxy_summary']} orders+={r['orders_created']}")
        print("\nResultados en resultados.json y reporte_proxy.md")
    finally:
        if proxy:
            proxy.terminate()
        backend.terminate()


if __name__ == "__main__":
    main()
