# -*- coding: utf-8 -*-
"""Show /MCP-BRAN and capture the pipe."""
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
!!CE = /MCP-BRAN
ADD CE
!!CE = /*
!p = '/MCP-BRAN'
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
                              "clientInfo": {"name": "show-pipe", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")
        st = call(c, "pdms_status", {})
        pid = (st.get("pdms_processes") or [{}])[0].get("pid")
        r = call(c, "pdms_run_macro", {"content": MACRO, "allow_write": True,
                                       "backend": "live"})
        print("view ok:", r.get("ok"), "errors:", r.get("errors"))
    finally:
        c.close()

    out = str(ROOT / "pipe.png")
    p = subprocess.run([sys.executable, "-I", str(ROOT / "tools" / "shot_pdms.py"),
                        pid, out], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    print(p.stdout.strip())
    print(p.stderr.strip())
    return 0 if Path(out).is_file() else 2


if __name__ == "__main__":
    sys.exit(main())
