# -*- coding: utf-8 -*-
"""Probe the current CE, its branch head and positions."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tools"))
from mcp_client import Client  # noqa: E402
from build_steve import call  # noqa: E402

EXPRS = [
    "!!CE.TYPE", "!!CE.NAME",
    "!!CE.OWNER.TYPE", "!!CE.OWNER.NAME",
    "!!CE.OWNER.HPOS.E", "!!CE.OWNER.HPOS.N", "!!CE.OWNER.HPOS.U",
    "!!CE.POS.E", "!!CE.POS.N", "!!CE.POS.U",
    "!!CE.POS.DISTANCE(!!CE.OWNER.HPOS)",
]


def main() -> int:
    c = Client()
    try:
        c.send("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                              "clientInfo": {"name": "head-probe", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")
        for e in EXPRS:
            r = call(c, "pdms_eval", {"expression": e, "backend": "live"})
            print("%-42s => %-24s ok=%s %s" % (
                e, r.get("value"), r.get("ok"),
                (r.get("errors") or [""])[0][:80]))
        return 0
    finally:
        c.close()


if __name__ == "__main__":
    sys.exit(main())
