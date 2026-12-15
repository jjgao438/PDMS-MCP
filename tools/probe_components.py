# -*- coding: utf-8 -*-
"""Read existing FLAN/GASK catalogue component attributes (STYP/BORE)."""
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
    res = ROOT / "component-probe.txt"
    rp = pml.pml_path(res)
    macro = """$S-
OnError Continue
!f = object FILE('%s')
!f.open('WRITE')
!p = '=23584/5556'
!e = !p.dbref()
!s = !e.SPREF
!f.writeRecord('FLAN_TYPE=' & !e.TYPE)
!f.writeRecord('FLAN_SPREF_TYPE=' & !s.TYPE)
!f.writeRecord('FLAN_SPREF_NAME=' & !s.NAME)
!f.writeRecord('FLAN_SPREF_STYP=' & !s.STYP)
!f.writeRecord('FLAN_SPREF_BORE=' & !s.BORE)
!p = '=23584/5555'
!e = !p.dbref()
!s = !e.SPREF
!f.writeRecord('GASK_TYPE=' & !e.TYPE)
!f.writeRecord('GASK_SPREF_TYPE=' & !s.TYPE)
!f.writeRecord('GASK_SPREF_NAME=' & !s.NAME)
!f.writeRecord('GASK_SPREF_STYP=' & !s.STYP)
!f.writeRecord('GASK_SPREF_BORE=' & !s.BORE)
!f.close()
$S+
""" % rp
    c = Client()
    try:
        c.send("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                              "clientInfo": {"name": "comp-probe", "version": "0"}})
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
