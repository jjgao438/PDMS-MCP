# -*- coding: utf-8 -*-
"""Write spec/valve attributes to a result file, then read it."""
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
    res = ROOT / "spec-probe.txt"
    rp = pml.pml_path(res)
    macro = """$S-
OnError Continue
!f = object FILE('%s')
!f.open('WRITE')
!p = '=15192/380350'
!e = !p.dbref()
!f.writeRecord('SELE_TYPE=' & !e.TYPE)
!f.writeRecord('SELE_NAME=' & !e.NAME)
!s = !e.SPREF
!f.writeRecord('SPREF_TYPE=' & !s.TYPE)
!f.writeRecord('SPREF_NAME=' & !s.NAME)
!f.writeRecord('SPREF_STYP=' & !s.STYP)
!f.writeRecord('SPREF_BORE=' & !s.BORE)
!col = ARRAY()
var !col collect all (VALV) for /*
!n = 0
do !v values !col
  !n = !n + 1
  if (!n lt 6) then
    !f.writeRecord('VALV=' & !v.NAME)
    !vs = !v.SPREF
    !f.writeRecord('VSPREF_TYPE=' & !vs.TYPE)
    !f.writeRecord('VSPREF_NAME=' & !vs.NAME)
    !f.writeRecord('VSPREF_STYP=' & !vs.STYP)
    !f.writeRecord('VSPREF_BORE=' & !vs.BORE)
  endif
enddo
!f.writeRecord('VALV_COUNT=' & !n)
!f.close()
$S+
""" % rp
    c = Client()
    try:
        c.send("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                              "clientInfo": {"name": "spec-probe", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")
        r = call(c, "pdms_run_macro", {"content": macro, "allow_write": True,
                                       "backend": "live"})
        print("ok:", r.get("ok"), "errors:", r.get("errors"))
    finally:
        c.close()
    data = pml.read_result_file(str(res))
    print("--- result file ---")
    if data:
        for line in data.get("_lines", []):
            print(line)
    else:
        print("(missing)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
