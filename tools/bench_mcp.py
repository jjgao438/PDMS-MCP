# -*- coding: utf-8 -*-
"""Benchmark the MCP tools (warm measurements, wall clock)."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tools"))
from mcp_client import Client  # noqa: E402
from build_steve import call  # noqa: E402


def timed(c, name, tool, args, repeat=2):
    times = []
    last = None
    for _ in range(repeat):
        t0 = time.perf_counter()
        last = call(c, tool, args)
        times.append((time.perf_counter() - t0) * 1000)
    print("%-16s %7.1f ms  (runs: %s)" % (
        name, times[-1], ", ".join("%.0f" % t for t in times)))
    return last


def main() -> int:
    c = Client()
    try:
        c.send("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                              "clientInfo": {"name": "bench", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")

        # warm up both backends
        call(c, "pdms_exec", {"commands": ["Q PROJECT"], "backend": "tty"})
        call(c, "pdms_exec", {"commands": ["Q PROJECT"], "backend": "live"})

        timed(c, "status", "pdms_status", {})
        timed(c, "exec tty", "pdms_exec", {"commands": ["Q PROJECT"], "backend": "tty"})
        timed(c, "exec live", "pdms_exec", {"commands": ["Q PROJECT"], "backend": "live"})
        timed(c, "element tty", "pdms_element",
              {"path": "/STEVE-HEAD", "backend": "tty"})
        timed(c, "element live", "pdms_element",
              {"path": "/STEVE-HEAD", "backend": "live"})
        timed(c, "members tty", "pdms_members",
              {"path": "/STEVE-STRU", "limit": 5, "backend": "tty"})
        timed(c, "members live", "pdms_members",
              {"path": "/STEVE-STRU", "limit": 5, "backend": "live"})

        miss = call(c, "pdms_element", {"path": "/NO_SUCH_MCP_ELEMENT",
                                        "backend": "tty"})
        print("not-found tty:", miss.get("found"), miss.get("errors"))
        miss = call(c, "pdms_element", {"path": "/NO_SUCH_MCP_ELEMENT",
                                        "backend": "live"})
        print("not-found live:", miss.get("found"), miss.get("errors"))
        return 0
    finally:
        c.close()


if __name__ == "__main__":
    sys.exit(main())
