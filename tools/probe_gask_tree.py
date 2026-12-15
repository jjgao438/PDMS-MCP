# -*- coding: utf-8 -*-
"""Find the GASK question and list its 200 mm SPCOs."""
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


def find_gask_question(c) -> str:
    res = ROOT / "gask-question.txt"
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
    if (!ta eq 'GASK') then
      !f.writeRecord('QNAME ' & !q.NAME)
    endif
  endif
enddo
!f.close()
$S+
""" % rp
    call(c, "pdms_run_macro", {"content": macro, "allow_write": True, "backend": "live"})
    data = pml.read_result_file(str(res))
    if data:
        for line in data.get("_lines", []):
            if line.startswith("QNAME "):
                return line[6:].strip()
    return ""


def main() -> int:
    c = Client()
    try:
        c.send("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                              "clientInfo": {"name": "gask-tree", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")
        q = find_gask_question(c)
        print("GASK question:", q)
        if not q:
            return 1
        r = call(c, "pdms_members", {"path": q, "limit": 50, "backend": "live"})
        print("answers:", r.get("count"))
        for m in (r.get("members") or []):
            n = m.get("name") or ""
            r2 = call(c, "pdms_members", {"path": n, "limit": 50, "backend": "live"})
            for s in (r2.get("members") or []):
                sn = s.get("name") or ""
                if "200" in sn:
                    print("  SPCO", sn)
        return 0
    finally:
        c.close()


if __name__ == "__main__":
    sys.exit(main())
