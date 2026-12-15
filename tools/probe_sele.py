# -*- coding: utf-8 -*-
"""Inspect a spec SELEC and its SPREF catalogue component."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tools"))
from mcp_client import Client  # noqa: E402
from build_steve import call  # noqa: E402

MACRO = """$S-
!p = '=15192/380350'
!e = !p.dbref()
!!CE = !e
Q VAR !!CE
Q VAR !!CE.SPREF
$S+
"""


def main() -> int:
    c = Client()
    try:
        c.send("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                              "clientInfo": {"name": "sele", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")
        r = call(c, "pdms_run_macro", {"content": MACRO, "allow_write": True,
                                       "backend": "live"})
        print("ok:", r.get("ok"), "errors:", r.get("errors"))
        print((r.get("output") or "")[:5000])
        return 0
    finally:
        c.close()


if __name__ == "__main__":
    sys.exit(main())
