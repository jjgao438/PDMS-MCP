# -*- coding: utf-8 -*-
"""Expand the VALV question's member tree to find its SPCO."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tools"))
from mcp_client import Client  # noqa: E402
from build_steve import call  # noqa: E402


def walk(c, path, depth=0, seen=None):
    if seen is None:
        seen = set()
    if path in seen or depth > 4:
        return
    seen.add(path)
    r = call(c, "pdms_members", {"path": path, "limit": 50, "backend": "live"})
    print("  " * depth + "%s -> %s" % (path, r.get("count")))
    for m in (r.get("members") or []):
        t = (m.get("type") or "").upper()
        n = m.get("name") or ""
        print("  " * (depth + 1) + "%-5s %s" % (t, n))
        if t in ("SELE", "SELEC") and n.startswith("="):
            walk(c, n, depth + 2, seen)
        if t == "SPCO":
            e = call(c, "pdms_element", {"path": n, "backend": "live"})
            print("  " * (depth + 2) + "SPCO %s styp? type=%s owner=%s" % (
                n, e.get("type"), e.get("owner")))


def main() -> int:
    c = Client()
    try:
        c.send("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                              "clientInfo": {"name": "valv-tree", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")
        walk(c, "=15192/381835")
        return 0
    finally:
        c.close()


if __name__ == "__main__":
    sys.exit(main())
