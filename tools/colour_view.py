# -*- coding: utf-8 -*-
"""Colour the Steve view (PDMS BOX has no colour attribute; colour is view-level).

Uses ADD CE COLOUR <n> for every box/pyram, zooms all views to the STRU, and
captures the PDMS window to steve-colour.png.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tools"))
from mcp_client import Client  # noqa: E402
from build_steve import call  # noqa: E402
from build_steve_sword import COLOURS, SWORD_BOXES  # noqa: E402


def main() -> int:
    c = Client()
    try:
        c.send("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                              "clientInfo": {"name": "colour-view", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")

        st = call(c, "pdms_status", {})
        procs = st.get("pdms_processes") or []
        if not procs:
            print("no des.exe")
            return 1
        pid = procs[0]["pid"]
        print("pdms pid:", pid)

        lines = ["$S-", "REMOVE ALL"]
        for path, col in COLOURS:
            lines.append("!!CE = %s" % path)
            lines.append("ADD CE COLOUR %d" % col)
        for name, xl, yl, zl, e, n, u, col in SWORD_BOXES:
            lines.append("!!CE = /STEVE-%s" % name)
            lines.append("ADD CE COLOUR %d" % col)
        lines.append("!!CE = /STEVE-SWORD-TIP")
        lines.append("ADD CE COLOUR %d" % 6)
        lines += [
            "!!CE = /*",
            "!p = '/STEVE-STRU'",
            "!e = !p.dbref()",
            "do !v values !!gphViews.views",
            "  !!gphViews.limits(!v, !e)",
            "enddo",
            "!!gphViews.refreshAllViews()",
            "$S+",
        ]
        r = call(c, "pdms_run_macro", {"content": "\n".join(lines),
                                       "allow_write": True, "backend": "live"})
        print("colour view ok:", r.get("ok"), "errors:", r.get("errors"))
        print("output:", (r.get("output") or "")[:1200])
    finally:
        c.close()

    out = str(ROOT / "steve-colour.png")
    p = subprocess.run([sys.executable, "-I", str(ROOT / "tools" / "shot_pdms.py"),
                        pid, out], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    print(p.stdout.strip())
    print(p.stderr.strip())
    return 0 if Path(out).is_file() else 2


if __name__ == "__main__":
    sys.exit(main())
