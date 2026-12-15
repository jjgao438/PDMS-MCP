# -*- coding: utf-8 -*-
"""Build a pipe at the origin with a valve, flanges and gaskets.

Uses the Sample project spec /A3B (200 mm):
  flange SPCO /A3B/FWD200 (STYP WN)
  gasket SPCO /A3B/GC200  (STYP G)
  valve  SPCO /A3B/VG200  (STYP VG, gate valve)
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


def main() -> int:
    c = Client()
    try:
        c.send("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                              "clientInfo": {"name": "pipe", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")
        st = call(c, "pdms_status", {})
        pid = (st.get("pdms_processes") or [{}])[0].get("pid")
        print("pdms pid:", pid)

        suffix = ""
        existing = call(c, "pdms_element", {"path": "/MCP-PIPE-ZONE", "backend": "live"})
        if existing.get("found"):
            suffix = "-" + time.strftime("%H%M%S")
        zone = "/MCP-PIPE-ZONE" + suffix
        pipe = "/MCP-PIPE" + suffix
        bran = "/MCP-BRAN" + suffix
        p = "MCP" + suffix + "-"

        cmds = [
            "MARKDB 'MCP pipe with valve'",
            "!!CE = /STABILIZER",
            "NEW ZONE " + zone,
            "NEW PIPE " + pipe,
            "NEW BRAN " + bran,
            "PSPEC /A3B",
            "HBOR 200",
            "TBOR 200",
            "HPOS E 0 N 0 U 0",
            "TPOS E 3000 N 0 U 0",
            "NEW FLAN /%sFLAN-1 SPREF /A3B STYP WN" % p,
            "END",
            "NEW GASK /%sGASK-1 SPREF /A3B STYP G" % p,
            "END",
            "NEW VALV /%sVALV-1 SPREF /A3B STYP VG" % p,
            "END",
            "NEW GASK /%sGASK-2 SPREF /A3B STYP G" % p,
            "END",
            "NEW FLAN /%sFLAN-2 SPREF /A3B STYP WN" % p,
            "END",
        ]
        r = call(c, "pdms_exec", {"commands": cmds, "allow_write": True,
                                  "backend": "live"})
        print("build ok:", r.get("ok"), "errors:", r.get("errors"))
        print("output:", (r.get("output") or "")[:2000])

        m = call(c, "pdms_members", {"path": bran, "limit": 20, "backend": "live"})
        print("branch:", bran, "found:", m.get("found"), "count:", m.get("count"))
        for x in (m.get("members") or []):
            print("   %-5s %s" % (x.get("type"), x.get("name")))

        if m.get("found"):
            vlines = [
                "$S-",
                "REMOVE ALL",
                "!!CE = " + bran,
                "ADD CE",
                "!!CE = /*",
                "!p = '%s'" % bran,
                "!e = !p.dbref()",
                "do !v values !!gphViews.views",
                "  !!gphViews.limits(!v, !e)",
                "enddo",
                "!!gphViews.refreshAllViews()",
                "$S+",
            ]
            v = call(c, "pdms_run_macro", {"content": "\n".join(vlines),
                                           "allow_write": True, "backend": "live"})
            print("view ok:", v.get("ok"), "errors:", v.get("errors"))
    finally:
        c.close()

    out = str(ROOT / "pipe.png")
    p = subprocess.run([sys.executable, "-I", str(ROOT / "tools" / "shot_pdms.py"),
                        pid, out], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    print(p.stdout.strip())
    print(p.stderr.strip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
