# -*- coding: utf-8 -*-
"""Write valve/gasket connection types to a result file (live session)."""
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
    res = ROOT / "conn-types.txt"
    rp = pml.pml_path(res)
    macro = """$S-
OnError Continue
!f = object FILE('%s')
!f.open('WRITE')
!!CE = /MCP-VALV-1
!f.writeRecord('VALV_H=' & !!CE.HCONNECT)
!f.writeRecord('VALV_T=' & !!CE.TCONNECT)
!!CE = /MCP-GASK-1
!f.writeRecord('GASK_H=' & !!CE.HCONNECT)
!f.writeRecord('GASK_T=' & !!CE.TCONNECT)
!!CE = /MCP-FLAN-1
!f.writeRecord('FLAN_H=' & !!CE.HCONNECT)
!f.writeRecord('FLAN_T=' & !!CE.TCONNECT)
!f.close()
$S+
""" % rp
    c = Client()
    try:
        c.send("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                              "clientInfo": {"name": "conn-types", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")
        r = call(c, "pdms_run_macro", {"content": macro, "allow_write": True,
                                       "backend": "live"})
        print("ok:", r.get("ok"), "errors:", r.get("errors"))
    finally:
        c.close()
    data = pml.read_result_file(str(res))
    print("--- conn types ---")
    if data:
        for line in data.get("_lines", []):
            if line:
                print(line)
    else:
        print("(missing)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
