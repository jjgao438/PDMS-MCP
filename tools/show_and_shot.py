# -*- coding: utf-8 -*-
"""Show /STEVE-STRU in the current 3D view and capture the PDMS window."""
from __future__ import annotations

import json
import subprocess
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
                              "clientInfo": {"name": "show-steve", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")

        st = call(c, "pdms_status", {})
        procs = st.get("pdms_processes") or []
        if not procs:
            print("no des.exe running")
            return 1
        pid = procs[0]["pid"]
        print("pdms pid:", pid)

        cmds = [
            "REMOVE ALL",
            "!!CE = /STEVE-STRU",
            "ADD CE",
            "LIMITS",
            "!!gphViews.refreshAllViews()",
        ]
        r = call(c, "pdms_exec", {"commands": cmds, "allow_write": True,
                                  "backend": "live"})
        print("view ok:", r.get("ok"), "errors:", r.get("errors"))
        print("view output:", (r.get("output") or "")[:800])
    finally:
        c.close()

    out = str(ROOT / "steve.png")
    p = subprocess.run([sys.executable, "-I", str(ROOT / "tools" / "shot_pdms.py"),
                        pid, out], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    print(p.stdout.strip())
    print(p.stderr.strip())
    return 0 if Path(out).is_file() else 2


if __name__ == "__main__":
    sys.exit(main())
