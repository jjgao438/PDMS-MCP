# -*- coding: utf-8 -*-
"""Show /STEVE-STRU unselected, zoom all views to it, capture the window."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tools"))
from mcp_client import Client  # noqa: E402
from build_steve import call  # noqa: E402

MACRO = """$S-
REMOVE ALL
!!CE = /STEVE-STRU
ADD CE
!!CE = /*
!p = '/STEVE-STRU'
!e = !p.dbref()
do !v values !!gphViews.views
  !!gphViews.limits(!v, !e)
enddo
!!gphViews.refreshAllViews()
$S+
"""


def main() -> int:
    c = Client()
    try:
        c.send("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                              "clientInfo": {"name": "show-steve2", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")

        st = call(c, "pdms_status", {})
        procs = st.get("pdms_processes") or []
        if not procs:
            print("no des.exe running")
            return 1
        pid = procs[0]["pid"]
        print("pdms pid:", pid)

        r = call(c, "pdms_run_macro", {"content": MACRO, "allow_write": True,
                                       "backend": "live"})
        print("view ok:", r.get("ok"), "errors:", r.get("errors"))
        print("view output:", (r.get("output") or "")[:1200])
    finally:
        c.close()

    out = str(ROOT / "steve2.png")
    p = subprocess.run([sys.executable, "-I", str(ROOT / "tools" / "shot_pdms.py"),
                        pid, out], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    print(p.stdout.strip())
    print(p.stderr.strip())
    return 0 if Path(out).is_file() else 2


if __name__ == "__main__":
    sys.exit(main())
