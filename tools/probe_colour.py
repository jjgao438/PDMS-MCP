# -*- coding: utf-8 -*-
"""Probe Q COLOUR readback for the head box."""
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
                              "clientInfo": {"name": "probe-colour", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")
        for cmd in ("Q COLOUR OF /STEVE-HEAD", "Q COLOUR",
                    "!!CE = /STEVE-HEAD", "Q COLOUR"):
            r = call(c, "pdms_exec", {"commands": [cmd], "allow_write": True,
                                      "backend": "live"})
            print("CMD:", cmd)
            print("  ok=%s output=%r errors=%r" % (
                r.get("ok"), (r.get("output") or "")[:400], r.get("errors")))
        return 0
    finally:
        c.close()


if __name__ == "__main__":
    sys.exit(main())
