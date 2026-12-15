# -*- coding: utf-8 -*-
"""Build a detailed two-stage rocket in the live PDMS session.

Layout (mm), axis vertical at E 4000 / N 0 / U 0:
  launch mount 2400x2400x150 + 4 clamps
  5 engines (1 centre + 4 outer)
  lower stage D800 H3800 + 2 red stripes
  interstage D900 H200
  upper stage D600 H2400 + 2 blue stripes
  upper ring D700 H150
  nose PYRAM 600x600 -> 0, H1800
  escape tower D60 H600 + PYRAM tip
  4 swept fins (PYRAM), 4 portholes (CYLI discs), 2 feed lines
"""
from __future__ import annotations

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
CX, CY = 4000, 0

WHITE, RED, GREY, BLUE, YELLOW = 10, 2, 1, 7, 4

# name, kind, attrs, colour
PARTS = [
    ("MOUNT", "BOX", dict(XLEN=2400, YLEN=2400, ZLEN=150, E=CX, N=CY, U=75), GREY),
    ("CLAMP-E1", "BOX", dict(XLEN=200, YLEN=200, ZLEN=200, E=CX + 600, N=600, U=250), GREY),
    ("CLAMP-E2", "BOX", dict(XLEN=200, YLEN=200, ZLEN=200, E=CX + 600, N=-600, U=250), GREY),
    ("CLAMP-W1", "BOX", dict(XLEN=200, YLEN=200, ZLEN=200, E=CX - 600, N=600, U=250), GREY),
    ("CLAMP-W2", "BOX", dict(XLEN=200, YLEN=200, ZLEN=200, E=CX - 600, N=-600, U=250), GREY),
    ("ENGINE-C", "CYLI", dict(DIA=300, HEI=380, E=CX, N=CY, U=340), GREY),
    ("ENGINE-E", "CYLI", dict(DIA=260, HEI=350, E=CX + 280, N=CY, U=325), GREY),
    ("ENGINE-W", "CYLI", dict(DIA=260, HEI=350, E=CX - 280, N=CY, U=325), GREY),
    ("ENGINE-N", "CYLI", dict(DIA=260, HEI=350, E=CX, N=CY + 280, U=325), GREY),
    ("ENGINE-S", "CYLI", dict(DIA=260, HEI=350, E=CX, N=CY - 280, U=325), GREY),
    ("LOWER", "CYLI", dict(DIA=800, HEI=3800, E=CX, N=CY, U=2400), WHITE),
    ("LOWER-STRIPE-1", "CYLI", dict(DIA=810, HEI=80, E=CX, N=CY, U=1200), RED),
    ("LOWER-STRIPE-2", "CYLI", dict(DIA=810, HEI=80, E=CX, N=CY, U=3000), RED),
    ("INTERSTAGE", "CYLI", dict(DIA=900, HEI=200, E=CX, N=CY, U=4400), RED),
    ("UPPER", "CYLI", dict(DIA=600, HEI=2400, E=CX, N=CY, U=5700), WHITE),
    ("UPPER-STRIPE-1", "CYLI", dict(DIA=610, HEI=60, E=CX, N=CY, U=5200), BLUE),
    ("UPPER-STRIPE-2", "CYLI", dict(DIA=610, HEI=60, E=CX, N=CY, U=6400), BLUE),
    ("UPPER-RING", "CYLI", dict(DIA=700, HEI=150, E=CX, N=CY, U=6975), RED),
    ("NOSE", "PYRAM", dict(XBOTTOM=600, YBOTTOM=600, XTOP=0, YTOP=0,
                           HEIGHT=1800, E=CX, N=CY, U=7950), RED),
    ("TOWER", "CYLI", dict(DIA=60, HEI=600, E=CX, N=CY, U=9150), GREY),
    ("TOWER-TIP", "PYRAM", dict(XBOTTOM=100, YBOTTOM=100, XTOP=0, YTOP=0,
                                HEIGHT=200, E=CX, N=CY, U=9550), YELLOW),
    ("FIN-E", "PYRAM", dict(XBOTTOM=800, YBOTTOM=40, XTOP=0, YTOP=40,
                            HEIGHT=2200, E=CX + 800, N=CY, U=1600), RED),
    ("FIN-W", "PYRAM", dict(XBOTTOM=800, YBOTTOM=40, XTOP=0, YTOP=40,
                            HEIGHT=2200, E=CX - 800, N=CY, U=1600), RED),
    ("FIN-N", "PYRAM", dict(XBOTTOM=40, YBOTTOM=800, XTOP=40, YTOP=0,
                            HEIGHT=2200, E=CX, N=CY + 800, U=1600), RED),
    ("FIN-S", "PYRAM", dict(XBOTTOM=40, YBOTTOM=800, XTOP=40, YTOP=0,
                            HEIGHT=2200, E=CX, N=CY - 800, U=1600), RED),
    ("PORT-E", "CYLI", dict(DIA=120, HEI=20, E=CX + 310, N=CY, U=6000,
                            ORI="Y IS U AND Z IS E"), BLUE),
    ("PORT-W", "CYLI", dict(DIA=120, HEI=20, E=CX - 310, N=CY, U=6000,
                            ORI="Y IS U AND Z IS W"), BLUE),
    ("PORT-N", "CYLI", dict(DIA=120, HEI=20, E=CX, N=CY + 310, U=6000,
                            ORI="Y IS U AND Z IS N"), BLUE),
    ("PORT-S", "CYLI", dict(DIA=120, HEI=20, E=CX, N=CY - 310, U=6000,
                            ORI="Y IS U AND Z IS S"), BLUE),
    ("FEED-E1", "CYLI", dict(DIA=40, HEI=3200, E=CX + 430, N=100, U=2100), GREY),
    ("FEED-E2", "CYLI", dict(DIA=40, HEI=3200, E=CX + 430, N=-100, U=2100), GREY),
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
    if kind == "PYRAM":
        return ("NEW PYRAM %s POS E %d N %d U %d XBOTTOM %d YBOTTOM %d "
                "XTOP %d YTOP %d HEIGHT %d"
                % (n, a["E"], a["N"], a["U"], a["XBOTTOM"], a["YBOTTOM"],
                   a["XTOP"], a["YTOP"], a["HEIGHT"]))
    raise ValueError(kind)


def main() -> int:
    c = Client()
    try:
        c.send("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                              "clientInfo": {"name": "rocket", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")
        st = call(c, "pdms_status", {})
        pid = (st.get("pdms_processes") or [{}])[0].get("pid")
        print("pdms pid:", pid)

        suffix = ""
        existing = call(c, "pdms_element", {"path": "/ROCKET-ZONE", "backend": "live"})
        if existing.get("found"):
            suffix = "-" + time.strftime("%H%M%S")
            print("zone exists, suffix:", suffix)
        zone = "/ROCKET-ZONE" + suffix
        stru = "/ROCKET-STRU" + suffix
        prefix = "ROCKET" + suffix + "-"

        lines = ["$S-", "MARKDB 'MCP rocket'",
                 "!!CE = " + SITE, "NEW ZONE " + zone, "  NEW STRU " + stru]
        for name, kind, attrs, col in PARTS:
            lines.append("    " + part_line(prefix, name, kind, attrs))
            lines.append("    END")
        lines += ["  END", "END", "$S+"]
        r = call(c, "pdms_run_macro", {"content": "\n".join(lines),
                                       "allow_write": True, "backend": "live"})
        print("build ok:", r.get("ok"), "errors:", r.get("errors"))
        print("output:", (r.get("output") or "")[:1800])

        mem = call(c, "pdms_members", {"path": stru, "limit": 80, "backend": "live"})
        print("members:", mem.get("found"), mem.get("count"))
        for m in mem.get("members", []):
            print("   %-5s %s" % (m.get("type"), m.get("name")))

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

    out = str(ROOT / "rocket.png")
    p = subprocess.run([sys.executable, "-I", str(ROOT / "tools" / "shot_pdms.py"),
                        pid, out], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    print(p.stdout.strip())
    print(p.stderr.strip())
    return 0 if Path(out).is_file() else 2


if __name__ == "__main__":
    sys.exit(main())
