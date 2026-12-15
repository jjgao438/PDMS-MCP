# -*- coding: utf-8 -*-
"""Collect every SPCO under /A3B with a PML collection."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tools"))
from mcp_client import Client  # noqa: E402
from build_steve import call  # noqa: E402
import pml  # noqa: E402


def main() -> int:
    res = ROOT / "spco-collect.txt"
    rp = pml.pml_path(res)
    macro = """$S-
OnError Continue
!f = object FILE('%s')
!f.open('WRITE')
!col = ARRAY()
var !col collect all (SPCO) for /A3B
!n = !col.SIZE()
!f.writeRecord('COUNT=' & !n)
do !i from 1 to !n
  if (!i lt 301) then
    !v = !col[!i]
    !f.writeRecord('TYPE ' & !v.TYPE)
    !f.writeRecord('NAME ' & !v.NAME)
    !f.writeRecord('STYP ' & !v.STYP)
  endif
enddo
!f.close()
$S+
""" % rp
    c = Client()
    try:
        c.send("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                              "clientInfo": {"name": "spco-collect", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")
        r = call(c, "pdms_run_macro", {"content": macro, "allow_write": True,
                                       "backend": "live"})
        print("ok:", r.get("ok"), "errors:", r.get("errors"))
    finally:
        c.close()
    data = pml.read_result_file(str(res))
    print("--- SPCOs ---")
    if data:
        for line in data.get("_lines", []):
            if line:
                print(line)
    else:
        print("(missing)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
