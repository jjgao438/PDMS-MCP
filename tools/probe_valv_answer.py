# -*- coding: utf-8 -*-
"""Find the VALV answer SPCO (name + STYP) under the /A3B spec."""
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
    res = ROOT / "valv-answer.txt"
    rp = pml.pml_path(res)
    macro = """$S-
OnError Continue
!f = object FILE('%s')
!f.open('WRITE')
!p = '=15192/229403'
!s = !p.dbref()
do !q values !s.MEMBERS
  if (!q.TYPE eq 'SELE') then
    !ta = !q.TANSWER
    if (!ta eq 'VALV') then
      !f.writeRecord('QNAME ' & !q.NAME)
      do !a values !q.MEMBERS
        do !c values !a.MEMBERS
          if (!c.TYPE eq 'SPCO') then
            !f.writeRecord('SPCO ' & !c.NAME & ' STYP ' & !c.STYP)
          endif
        enddo
      enddo
    endif
  endif
enddo
!f.close()
$S+
""" % rp
    c = Client()
    try:
        c.send("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                              "clientInfo": {"name": "valv-answer", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")
        r = call(c, "pdms_run_macro", {"content": macro, "allow_write": True,
                                       "backend": "live"})
        print("ok:", r.get("ok"), "errors:", r.get("errors"))
    finally:
        c.close()
    data = pml.read_result_file(str(res))
    print("--- VALV answer ---")
    if data:
        for line in data.get("_lines", []):
            if line:
                print(line)
    else:
        print("(missing)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
