# -*- coding: utf-8 -*-
"""Locate the /A3B catalogue SPCOs and look for a valve."""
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
                              "clientInfo": {"name": "spco", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")
        for path in ("/A3B/FWD200", "/A3B/GC200"):
            r = call(c, "pdms_element", {"path": path, "backend": "live"})
            print(path, "=>", r.get("found"), r.get("type"), r.get("name"),
                  "owner=", r.get("owner"), r.get("errors"))
        # list the owner of the first SPCO
        r = call(c, "pdms_element", {"path": "/A3B/FWD200", "backend": "live"})
        owner = r.get("owner")
        if owner:
            m = call(c, "pdms_members", {"path": owner, "limit": 200, "backend": "live"})
            print("owner members:", owner, m.get("found"), m.get("count"))
            for x in (m.get("members") or []):
                n = x.get("name") or ""
                t = x.get("type") or ""
                if "VALV" in t.upper() or "VALV" in n.upper() or "GATE" in n.upper() \
                        or "BALL" in n.upper() or "GLOB" in n.upper():
                    print("  CANDIDATE %-5s %s" % (t, n))
        return 0
    finally:
        c.close()


if __name__ == "__main__":
    sys.exit(main())
