# -*- coding: utf-8 -*-
"""List the STYP values of the /A3B spec's SELE members."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tools"))
from mcp_client import Client  # noqa: E402
from build_steve import call  # noqa: E402

MACRO = """$S-
!p = '=15192/229403'
!s = !p.dbref()
do !m values !s.MEMBERS
  !t = !m.TYPE
  if (!t eq 'SELE') then
    !st = !m.STYP
    !l = 'SELE ' & !st
    $P $!l
  endif
enddo
$S+
"""


def main() -> int:
    c = Client()
    try:
        c.send("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                              "clientInfo": {"name": "styp", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")
        r = call(c, "pdms_run_macro", {"content": MACRO, "allow_write": True,
                                       "backend": "live"})
        print("ok:", r.get("ok"), "errors:", r.get("errors"))
        print(r.get("output") or "")
        return 0
    finally:
        c.close()


if __name__ == "__main__":
    sys.exit(main())
