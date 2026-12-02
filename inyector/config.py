"""Configuración del proxy: carga, validación, recarga en caliente."""
from __future__ import annotations

import copy
import os
import threading
import time
import yaml


DEFAULTS = {
    "listen_host": "127.0.0.1",
    "listen_port": 8080,
    "upstream_host": "127.0.0.1",
    "upstream_port": 8001,
    "admin_port": 8081,
    "seed": 42,
    "retry_window_s": 10.0,
    "faults": {
        "latency": {"enabled": False, "distribution": "fixed",
                    "fixed_ms": 300, "min_ms": 50, "max_ms": 500,
                    "mean_ms": 300, "std_ms": 100},
        "error_rate": {"enabled": False, "rate": 0.2, "codes": [500, 502, 503]},
        "abort": {"enabled": False, "rate": 0.2, "after_bytes": 100},
        "truncate": {"enabled": False, "rate": 0.2, "keep_bytes": 50},
        "bandwidth": {"enabled": False, "bytes_per_sec": 8192},
    },
}


def _deep_merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config(path: str) -> dict:
    with open(path) as f:
        raw = yaml.safe_load(f) or {}
    return _deep_merge(DEFAULTS, raw)


class HotConfig:
    """Configuración thread-safe con recarga por fichero (mtime) y por API."""

    def __init__(self, path: str, poll_interval: float = 0.5):
        self.path = path
        self.poll_interval = poll_interval
        self._lock = threading.RLock()
        self._cfg = load_config(path)
        self._mtime = os.path.getmtime(path)
        self._version = 0
        self._stop = threading.Event()
        self._watcher = threading.Thread(target=self._watch_loop, daemon=True)
        self._watcher.start()

    def _watch_loop(self):
        while not self._stop.wait(self.poll_interval):
            try:
                m = os.path.getmtime(self.path)
            except OSError:
                continue
            if m != self._mtime:
                try:
                    self.reload()
                except Exception:
                    pass

    def get(self) -> dict:
        with self._lock:
            return copy.deepcopy(self._cfg)

    def update(self, patch: dict) -> dict:
        with self._lock:
            self._cfg = _deep_merge(self._cfg, patch or {})
            self._version += 1
            return copy.deepcopy(self._cfg)

    def replace(self, cfg: dict) -> dict:
        with self._lock:
            self._cfg = _deep_merge(DEFAULTS, cfg or {})
            self._version += 1
            return copy.deepcopy(self._cfg)

    def reload(self) -> dict:
        with self._lock:
            self._cfg = load_config(self.path)
            self._mtime = os.path.getmtime(self.path)
            self._version += 1
            return copy.deepcopy(self._cfg)

    @property
    def version(self) -> int:
        with self._lock:
            return self._version
