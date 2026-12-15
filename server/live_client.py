# -*- coding: utf-8 -*-
"""Client for the optional in-PDMS addin bridge (127.0.0.1 TCP, JSON lines).

The addin is built from addin/PDMSMCPAddin.cs.  It is NOT required: the MCP
server's default backend is the headless -tty session.  The live bridge only
adds the ability to run commands in the user's already-open GUI session.
"""
from __future__ import annotations

import json
import socket
import time
from dataclasses import dataclass

from config import Config


@dataclass
class LiveReply:
    ok: bool
    output: str = ""
    error: str = ""
    elapsed_ms: int = 0
    backend: str = "live"


class LiveUnavailable(RuntimeError):
    pass


class LiveClient:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self._last_check = 0.0
        self._last_ok = False

    def available(self, timeout: float = 0.8, ttl: float = 0.0) -> bool:
        now = time.time()
        if ttl > 0 and now - self._last_check < ttl:
            return self._last_ok
        try:
            with socket.create_connection(
                    (self.cfg.live_host, self.cfg.live_port), timeout=timeout):
                ok = True
        except OSError:
            ok = False
        self._last_check = time.time()
        self._last_ok = ok
        return ok

    def call(self, op: str, timeout: float | None = None, **kwargs) -> LiveReply:
        timeout = self.cfg.live_timeout_s if timeout is None else timeout
        payload = {"op": op}
        payload.update(kwargs)
        if self.cfg.live_token:
            payload["token"] = self.cfg.live_token
        line = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
        try:
            with socket.create_connection(
                    (self.cfg.live_host, self.cfg.live_port), timeout=5) as sock:
                sock.settimeout(timeout)
                sock.sendall(line)
                buf = bytearray()
                while True:
                    chunk = sock.recv(65536)
                    if not chunk:
                        break
                    buf.extend(chunk)
                    if b"\n" in buf:
                        break
        except OSError as exc:
            self._last_check = time.time()
            self._last_ok = False
            raise LiveUnavailable(
                "PDMS live 桥不可用（%s:%s）：%s"
                % (self.cfg.live_host, self.cfg.live_port, exc)) from exc
        text = buf.decode("utf-8", "replace").strip()
        if not text:
            raise LiveUnavailable("PDMS live 桥没有返回内容。")
        try:
            data = json.loads(text.splitlines()[0])
        except Exception as exc:
            raise LiveUnavailable("PDMS live 桥返回了无法解析的内容：%r" % text[:200]) from exc
        self._last_check = time.time()
        self._last_ok = True
        return LiveReply(
            ok=bool(data.get("ok")),
            output=str(data.get("output") or ""),
            error=str(data.get("error") or ""),
            elapsed_ms=int(data.get("elapsed_ms") or 0),
        )
