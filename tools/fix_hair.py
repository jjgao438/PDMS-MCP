# -*- coding: utf-8 -*-
"""Move the hair boxes outside the head so the brown hair is visible."""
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
!!CE = /STEVE-HAIR-TOP
POS E 0 N 0 U 1625
ENHANCE CE COLOUR 9
!!CE = /STEVE-HAIR-BACK
POS E 0 N 210 U 1400
ENHANCE CE COLOUR 9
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
                              "clientInfo": {"name": "fix-hair", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")
        st = call(c, "pdms_status", {})
        pid = (st.get("pdms_processes") or [{}])[0].get("pid")
        print("pdms pid:", pid)
        r = call(c, "pdms_run_macro", {"content": MACRO, "allow_write": True,
                                       "backend": "live"})
        print("hair ok:", r.get("ok"), "errors:", r.get("errors"))
        print("output:", (r.get("output") or "")[:1200])
    finally:
        c.close()

    out = str(ROOT / "steve-final.png")
    p = subprocess.run([sys.executable, "-I", str(ROOT / "tools" / "shot_pdms.py"),
                        pid, out], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    print(p.stdout.strip())
    print(p.stderr.strip())
    return 0 if Path(out).is_file() else 2


if __name__ == "__main__":
    sys.exit(main())
