# -*- coding: utf-8 -*-
"""Colour the Steve boxes and add a big diamond sword in the right hand.

Colour numbers verified on this machine via !!colourName():
1 grey, 2 red, 3 orange, 4 yellow, 5 green, 6 cyan, 7 blue, 8 violet,
9 brown, 10 white, 11 pink, 12 mauve, 13 turquoise, 14 indigo, 15 black.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tools"))
from mcp_client import Client  # noqa: E402
from build_steve import call  # noqa: E402

SKIN = 3      # orange
SHIRT = 6     # cyan
PANTS = 7     # blue
HAIR = 9      # brown
WHITE = 10
PUPIL = 14    # indigo
BLACK = 15
GOLD = 4      # yellow
BLADE = 6     # cyan

COLOURS = [
    ("/STEVE-LEG-L", PANTS),
    ("/STEVE-LEG-R", PANTS),
    ("/STEVE-BODY", SHIRT),
    ("/STEVE-ARM-L", SKIN),
    ("/STEVE-ARM-R", SKIN),
    ("/STEVE-HEAD", SKIN),
    ("/STEVE-HAIR-TOP", HAIR),
    ("/STEVE-HAIR-BACK", HAIR),
    ("/STEVE-EYE-L", WHITE),
    ("/STEVE-EYE-R", WHITE),
    ("/STEVE-PUPIL-L", PUPIL),
    ("/STEVE-PUPIL-R", PUPIL),
    ("/STEVE-MOUTH", BLACK),
]

# name, xlen, ylen, zlen, e, n, u, colour
SWORD_BOXES = [
    ("SWORD-POMMEL", 200, 150, 100, -300, -150, 550, GOLD),
    ("SWORD-HANDLE", 100, 100, 300, -300, -150, 750, HAIR),
    ("SWORD-GUARD",  400, 100, 100, -300, -150, 950, GOLD),
    ("SWORD-BLADE",  150,  50, 1200, -300, -150, 1600, BLADE),
]


def main() -> int:
    c = Client()
    try:
        c.send("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                              "clientInfo": {"name": "steve-sword", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")

        lines = [
            "$S-",
            "MARKDB 'MCP Steve sword and colours'",
            "!p = '/STEVE-STRU'",
            "!s = !p.dbref()",
        ]
        for path, col in COLOURS:
            lines.append("!!CE = %s" % path)
            lines.append("COLOUR CE %d" % col)
        lines.append("!!CE = !s")
        for name, xl, yl, zl, e, n, u, col in SWORD_BOXES:
            lines.append(
                "NEW BOX /STEVE-%s XLEN %d YLEN %d ZLEN %d POSITION E %d N %d U %d"
                % (name, xl, yl, zl, e, n, u))
            lines.append("COLOUR CE %d" % col)
            lines.append("END")
        # pointed tip: PYRAM POS is the height midpoint (U 2200..2400 -> 2300)
        lines.append(
            "NEW PYRAM /STEVE-SWORD-TIP POS E -300 N -150 U 2300 "
            "XBOTTOM 150 YBOTTOM 50 XTOP 0 YTOP 0 HEIGHT 200")
        lines.append("COLOUR CE %d" % BLADE)
        lines.append("END")
        lines.append("$S+")

        mac = ROOT / "macros" / "steve-sword.mac"
        w = call(c, "pml_write_macro", {"path": str(mac), "lines": lines})
        print("macro:", w.get("path"), "bytes:", w.get("bytes"), "error:", w.get("_isError"))
        if w.get("_isError"):
            print(json.dumps(w, ensure_ascii=False)[:1500])
            return 1

        run = call(c, "pdms_run_macro",
                   {"path": str(mac), "allow_write": True, "backend": "live"})
        print("run ok:", run.get("ok"))
        print("errors:", run.get("errors"))
        print("output:", (run.get("output") or "")[:1500])

        mem = call(c, "pdms_members", {"path": "/STEVE-STRU", "limit": 50, "backend": "live"})
        print("members found:", mem.get("found"), "count:", mem.get("count"))
        for m in mem.get("members", []):
            print("   %-6s %s" % (m.get("type"), m.get("name")))
        return 0
    finally:
        c.close()


if __name__ == "__main__":
    sys.exit(main())
