# -*- coding: utf-8 -*-
"""Build a pedestal eyewash station in the live PDMS session.

Layout (mm), at E 1500 / N 0 / U 0:
  base 600x600x50, pedestal D120 H950, bowl D500 H150,
  two nozzles D40 H120 + caps D60 H20, lever + rod, supply pipe/riser,
  foot pedal, sign post + board.

Colours are view-level ENHANCE (PDMS primitives have no colour attribute).
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tools"))
from mcp_client import Client  # noqa: E402
from build_steve import call  # noqa: E402

SITE = "/STABILIZER"
CX, CY = 1500, 0

GREEN, GREY, BLUE, YELLOW = 5, 1, 7, 4

# name, kind, attrs, colour
PARTS = [
    ("BASE", "BOX", dict(XLEN=600, YLEN=600, ZLEN=50, E=CX, N=CY, U=25), GREEN),
    ("PEDESTAL", "CYLI", dict(DIA=120, HEI=950, E=CX, N=CY, U=525), GREEN),
    ("BOWL", "CYLI", dict(DIA=500, HEI=150, E=CX, N=CY, U=1075), GREEN),
    ("NOZZLE-L", "CYLI", dict(DIA=40, HEI=120, E=CX - 80, N=CY, U=1210), BLUE),
    ("NOZZLE-R", "CYLI", dict(DIA=40, HEI=120, E=CX + 80, N=CY, U=1210), BLUE),
    ("CAP-L", "CYLI", dict(DIA=60, HEI=20, E=CX - 80, N=CY, U=1280), BLUE),
    ("CAP-R", "CYLI", dict(DIA=60, HEI=20, E=CX + 80, N=CY, U=1280), BLUE),
    ("LEVER", "BOX", dict(XLEN=300, YLEN=50, ZLEN=50, E=CX, N=-260, U=1000), YELLOW),
    ("LEVER-ROD", "CYLI", dict(DIA=30, HEI=200, E=CX, N=-260, U=900), YELLOW),
    ("PIPE", "CYLI", dict(DIA=60, HEI=500, E=CX, N=-250, U=200,
                         ORI="Y IS U AND Z IS N"), GREY),
    ("RISER", "CYLI", dict(DIA=60, HEI=200, E=CX, N=-500, U=100), GREY),
    ("PEDAL", "BOX", dict(XLEN=300, YLEN=200, ZLEN=30, E=CX, N=-350, U=60), YELLOW),
    ("SIGN-POST", "CYLI", dict(DIA=30, HEI=400, E=CX, N=200, U=1350), GREY),
    ("SIGN", "BOX", dict(XLEN=300, YLEN=20, ZLEN=200, E=CX, N=200, U=1650), GREEN),
]


def part_line(prefix: str, name: str, kind: str, a: dict) -> str:
    n = "/%s%s" % (prefix, name)
    if kind == "BOX":
        return ("NEW BOX %s XLEN %d YLEN %d ZLEN %d POSITION E %d N %d U %d"
                % (n, a["XLEN"], a["YLEN"], a["ZLEN"], a["E"], a["N"], a["U"]))
    if kind == "CYLI":
        ori = (" ORI %s" % a["ORI"]) if a.get("ORI") else ""
        return ("NEW CYLI %s DIA %d HEI %d%s POS E %d N %d U %d"
                % (n, a["DIA"], a["HEI"], ori, a["E"], a["N"], a["U"]))
    raise ValueError(kind)


def main() -> int:
    c = Client()
    try:
        c.send("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                              "clientInfo": {"name": "eyewash", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")
        st = call(c, "pdms_status", {})
        pid = (st.get("pdms_processes") or [{}])[0].get("pid")
        print("pdms pid:", pid)

        suffix = ""
        existing = call(c, "pdms_element", {"path": "/EYEWASH-ZONE", "backend": "live"})
        if existing.get("found"):
            suffix = "-" + time.strftime("%H%M%S")
            print("zone exists, suffix:", suffix)
        zone = "/EYEWASH-ZONE" + suffix
        stru = "/EYEWASH-STRU" + suffix
        prefix = "EYEWASH" + suffix + "-"

        lines = ["$S-", "MARKDB 'MCP eyewash station'",
                 "!!CE = " + SITE, "NEW ZONE " + zone, "  NEW STRU " + stru]
        for name, kind, attrs, col in PARTS:
            lines.append("    " + part_line(prefix, name, kind, attrs))
            lines.append("    END")
        lines += ["  END", "END", "$S+"]
        r = call(c, "pdms_run_macro", {"content": "\n".join(lines),
                                       "allow_write": True, "backend": "live"})
        print("build ok:", r.get("ok"), "errors:", r.get("errors"))
        print("output:", (r.get("output") or "")[:1500])

        mem = call(c, "pdms_members", {"path": stru, "limit": 50, "backend": "live"})
        print("members:", mem.get("found"), mem.get("count"))
        for m in mem.get("members", []):
            print("   %-5s %s" % (m.get("type"), m.get("name")))

        # view colours
        vlines = ["$S-", "REMOVE ALL", "!!CE = " + stru, "ADD CE"]
        for name, kind, attrs, col in PARTS:
            vlines.append("!!CE = /%s%s" % (prefix, name))
            vlines.append("ENHANCE CE COLOUR %d" % col)
        vlines += [
            "!!CE = /*",
            "!p = '%s'" % stru,
            "!e = !p.dbref()",
            "do !v values !!gphViews.views",
            "  !!gphViews.limits(!v, !e)",
            "enddo",
            "!!gphViews.refreshAllViews()",
            "$S+",
        ]
        r = call(c, "pdms_run_macro", {"content": "\n".join(vlines),
                                       "allow_write": True, "backend": "live"})
        print("view ok:", r.get("ok"), "errors:", r.get("errors"))
    finally:
        c.close()

    out = str(ROOT / "eyewash.png")
    p = subprocess.run([sys.executable, "-I", str(ROOT / "tools" / "shot_pdms.py"),
                        pid, out], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    print(p.stdout.strip())
    print(p.stderr.strip())
    return 0 if Path(out).is_file() else 2


if __name__ == "__main__":
    sys.exit(main())
