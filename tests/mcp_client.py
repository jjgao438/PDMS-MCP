# -*- coding: utf-8 -*-
"""Minimal MCP stdio client used for end-to-end tests."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

SERVER = str(Path(__file__).resolve().parents[1] / "server" / "pdms_mcp.py")
PY = sys.executable


class Client:
    def __init__(self, env=None):
        e = os.environ.copy()
        if env:
            e.update(env)
        self.proc = subprocess.Popen(
            [PY, "-u", "-I", SERVER],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            env=e, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self._id = 0

    def send(self, method, params=None):
        self._id += 1
        msg = {"jsonrpc": "2.0", "id": self._id, "method": method}
        if params is not None:
            msg["params"] = params
        self.proc.stdin.write((json.dumps(msg) + "\n").encode("utf-8"))
        self.proc.stdin.flush()
        return self._id

    def notify(self, method, params=None):
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        self.proc.stdin.write((json.dumps(msg) + "\n").encode("utf-8"))
        self.proc.stdin.flush()

    def read(self, timeout=300):
        # blocking readline; the caller sets the overall process timeout
        line = self.proc.stdout.readline()
        if not line:
            return None
        return json.loads(line.decode("utf-8", "replace"))

    def call(self, name, arguments=None, timeout=300):
        self.send("tools/call", {"name": name, "arguments": arguments or {}})
        return self.read(timeout)

    def close(self):
        try:
            self.proc.stdin.close()
        except Exception:
            pass
        try:
            self.proc.wait(timeout=30)
        except Exception:
            self.proc.kill()


def main():
    c = Client()
    try:
        c.send("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "test", "version": "0"},
        })
        print("INIT:", json.dumps(c.read(), ensure_ascii=False)[:500])
        c.notify("notifications/initialized")
        c.send("tools/list")
        tools = c.read()
        names = [t["name"] for t in tools["result"]["tools"]]
        print("TOOLS:", names)

        print("STATUS:", json.dumps(c.call("pdms_status"), ensure_ascii=False)[:800])
        print("LINT:", json.dumps(c.call("pml_lint", {
            "code": "!p = '%PDMSUSER%\\ddp.csv'\nmatch(!n,'*X*')"}), ensure_ascii=False)[:800])
        print("EXEC:", json.dumps(c.call("pdms_exec", {
            "commands": ["Q PROJECT", "Q VAR !!CE"]}), ensure_ascii=False)[:2000])
    finally:
        c.close()
        err = c.proc.stderr.read().decode("gbk", "replace")
        print("--- STDERR TAIL ---")
        print(err[-3000:])


if __name__ == "__main__":
    main()
