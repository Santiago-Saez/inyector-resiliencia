"""Decisión de fallos reproducible con semilla (random.Random dedicado)."""
from __future__ import annotations

import math
import random
import threading


class FaultDecider:
    """Un RNG con semilla + contador de secuencia => escenarios reproducibles.

    Cada petición consume draws en orden fijo:
      1. error_rate?   -> uniform()
      2. elección código -> choice()
      3. latencia      -> según distribución
      4. abort?        -> uniform()
      5. truncate?     -> uniform()
    Así, con la misma semilla y la misma secuencia de peticiones,
    la serie de fallos es idéntica.
    """

    def __init__(self, seed: int = 42):
        self._lock = threading.Lock()
        self.seed(seed)

    def seed(self, seed: int):
        with self._lock:
            self.rng = random.Random(seed)
            self.seed_value = seed
            self.seq = 0

    def reseet_from_config(self, cfg: dict):
        self.seed(int(cfg.get("seed", 42)))

    def decide(self, cfg: dict) -> dict:
        faults = cfg.get("faults", {})
        with self._lock:
            self.seq += 1
            seq = self.seq
            plan: dict = {"seq": seq, "inject_error": False,
                          "error_code": None, "latency_ms": 0.0,
                          "abort": False, "abort_after": 0,
                          "truncate": False, "truncate_keep": 0,
                          "throttle_bps": 0}

            er = faults.get("error_rate", {})
            if er.get("enabled"):
                r = self.rng.random()
                plan["error_roll"] = r
                if r < float(er.get("rate", 0)):
                    codes = er.get("codes", [503]) or [503]
                    plan["inject_error"] = True
                    plan["error_code"] = self.rng.choice(list(codes))

            lat = faults.get("latency", {})
            if lat.get("enabled"):
                plan["latency_ms"] = max(0.0, self._latency(lat))

            ab = faults.get("abort", {})
            if ab.get("enabled"):
                r = self.rng.random()
                plan["abort_roll"] = r
                if r < float(ab.get("rate", 0)):
                    plan["abort"] = True
                    plan["abort_after"] = int(ab.get("after_bytes", 100))

            tr = faults.get("truncate", {})
            # truncate y abort son excluyentes: abort gana si ambos salen.
            if tr.get("enabled"):
                r = self.rng.random()
                plan["truncate_roll"] = r
                if r < float(tr.get("rate", 0)) and not plan["abort"]:
                    plan["truncate"] = True
                    plan["truncate_keep"] = int(tr.get("keep_bytes", 50))

            bw = faults.get("bandwidth", {})
            if bw.get("enabled"):
                plan["throttle_bps"] = int(bw.get("bytes_per_sec", 0))

            return plan

    def _latency(self, lat: dict) -> float:
        d = (lat.get("distribution", "fixed") or "fixed").lower()
        if d == "fixed":
            return float(lat.get("fixed_ms", 100))
        if d == "uniform":
            return self.rng.uniform(float(lat.get("min_ms", 0)),
                                    float(lat.get("max_ms", 500)))
        if d in ("normal", "gaussian"):
            return max(0.0, self.rng.gauss(float(lat.get("mean_ms", 200)),
                                           float(lat.get("std_ms", 50))))
        if d == "exponential":
            mean = float(lat.get("mean_ms", 200))
            return -mean * math.log(max(1e-9, 1.0 - self.rng.random()))
        # fallback
        return float(lat.get("fixed_ms", 100))
