# -*- coding: utf-8 -*-
"""Probe the Sample project's piping spec and its members."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tools"))
from mcp_client import Client  # noqa: E402
from build_steve import call  # noqa: E402


def main() -> int:
    c = Client()
    try:
        c.send("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                              "clientInfo": {"name": "pipe-spec", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")

        # set CE to the existing branch and read its spec/bore
        call(c, "pdms_exec", {"commands": ["!!CE = /200-B-4-B1"], "backend": "live"})
        for expr in ("!!CE.PSPEC.NAME", "!!CE.PSPEC.TYPE", "!!CE.HBOR", "!!CE.TBOR"):
            r = call(c, "pdms_eval", {"expression": expr, "backend": "live"})
            print(expr, "=>", r.get("value"), r.get("errors"))

        for path in ("=15192/229403", "=15192/66983"):
            r = call(c, "pdms_element", {"path": path, "backend": "live"})
            print("ELEMENT", path, "=>", r.get("found"), r.get("type"), r.get("name"),
                  r.get("owner"), r.get("errors"))
            m = call(c, "pdms_members", {"path": path, "limit": 40, "backend": "live"})
            print("  members:", m.get("count"))
            for x in (m.get("members") or [])[:20]:
                print("   %-6s %s" % (x.get("type"), x.get("name")))
        return 0
    finally:
        c.close()


if __name__ == "__main__":
    sys.exit(main())
