# -*- coding: utf-8 -*-
"""Move the current pipe head to 500 mm from the current flange, keeping the flange fixed.

Current state (measured): CE = FLAN =23584/5574, owner BRAN /250-B-5-B2,
head-to-CE distance 1.5 mm.  The head is moved backwards along the branch
head direction so the head-to-flange distance becomes 500 mm.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tools"))
from mcp_client import Client  # noqa: E402
from build_steve import call  # noqa: E402
import pml  # noqa: E402

BRAN = "/250-B-5-B2"
CE = "=23584/5574"


def read_pos(c, tag: str) -> dict | None:
    res = ROOT / ("pos-%s.txt" % tag)
    rp = pml.pml_path(res)
    macro = """$S-
OnError Continue
!f = object FILE('%s')
!f.open('WRITE')
!!CE = %s
!b = !!CE
!p = !b.HPOS
!f.writeRecord('HPOS=' & !p.STRING())
!f.writeRecord('HE=' & !p.E)
!f.writeRecord('HN=' & !p.N)
!f.writeRecord('HU=' & !p.U)
!d = !b.HDIR
!f.writeRecord('HDIR=' & !d.STRING())
!!CE = %s
!c = !!CE
!q = !c.POS
!f.writeRecord('CEPOS=' & !q.STRING())
!f.writeRecord('CE_E=' & !q.E)
!f.writeRecord('CE_N=' & !q.N)
!f.writeRecord('CE_U=' & !q.U)
!f.close()
$S+
""" % (rp, BRAN, CE)
    r = call(c, "pdms_run_macro", {"content": macro, "allow_write": True,
                                   "backend": "live"})
    data = pml.read_result_file(str(res))
    if not data:
        print(tag, "probe missing", r.get("errors"))
        return None
    out = {}
    for line in data.get("_lines", []):
        if "=" in line:
            k, _, v = line.partition("=")
            out[k.strip()] = v.strip()
    print(tag, "probe:", out)
    return out


def num(v: str) -> float:
    m = re.search(r"([-+]?\d+(?:\.\d+)?)", v or "")
    return float(m.group(1)) if m else 0.0


def parse_str_pos(s: str | None) -> tuple[float, float, float]:
    m = re.search(
        r"E\s*([-+]?\d+(?:\.\d+)?)mm\s*N\s*([-+]?\d+(?:\.\d+)?)mm\s*U\s*([-+]?\d+(?:\.\d+)?)mm",
        s or "")
    if not m:
        return (0.0, 0.0, 0.0)
    return (float(m.group(1)), float(m.group(2)), float(m.group(3)))


def parse_pos(d: dict, prefix: str) -> tuple[float, float, float]:
    return (num(d.get(prefix + "_E", "0")),
            num(d.get(prefix + "_N", "0")),
            num(d.get(prefix + "_U", "0")))


def main() -> int:
    c = Client()
    try:
        c.send("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                              "clientInfo": {"name": "move-head", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")

        before = read_pos(c, "before")
        if not before:
            return 1
        h = (parse_pos(before, "HE") if "HE_E" in before
             else parse_str_pos(before.get("HPOS")))
        ce = (parse_pos(before, "CE") if "CE_E" in before
              else parse_str_pos(before.get("CEPOS")))
        dist = ((ce[0] - h[0]) ** 2 + (ce[1] - h[1]) ** 2 + (ce[2] - h[2]) ** 2) ** 0.5
        print("head:", h, "CE:", ce, "dist:", dist)
        if dist <= 0.001:
            print("head and CE coincide; cannot infer direction")
            return 2
        # unit vector from head toward CE (the branch head direction)
        u = ((ce[0] - h[0]) / dist, (ce[1] - h[1]) / dist, (ce[2] - h[2]) / dist)
        target = (ce[0] - 500.0 * u[0],
                  ce[1] - 500.0 * u[1],
                  ce[2] - 500.0 * u[2])
        print("unit:", u, "target head:", target)

        cmds = [
            "MARKDB 'MCP move head 500 from CE'",
            "!!CE = " + BRAN,
            "HPOS E %.3f N %.3f U %.3f" % target,
        ]
        r = call(c, "pdms_exec", {"commands": cmds, "allow_write": True,
                                  "backend": "live"})
        print("move ok:", r.get("ok"), "errors:", r.get("errors"))
        print("move output:", (r.get("output") or "")[-500:])

        # verify: CE must stay, head-to-CE distance must be 500
        call(c, "pdms_exec", {"commands": ["!!CE = " + CE], "backend": "live"})
        d = call(c, "pdms_eval", {"expression": "!!CE.POS.DISTANCE(!!CE.OWNER.HPOS)",
                                  "backend": "live"})
        print("distance after:", d.get("value"), "ok:", d.get("ok"),
              d.get("errors"))
        after = read_pos(c, "after")
        if after:
            h2 = (parse_pos(after, "HE") if "HE_E" in after
                  else parse_str_pos(after.get("HPOS")))
            ce2 = (parse_pos(after, "CE") if "CE_E" in after
                   else parse_str_pos(after.get("CEPOS")))
            print("head after:", h2, "CE after:", ce2)
            moved = ((ce2[0] - ce[0]) ** 2 + (ce2[1] - ce[1]) ** 2 +
                     (ce2[2] - ce[2]) ** 2) ** 0.5
            print("CE movement: %.3f mm" % moved)
        return 0
    finally:
        c.close()


if __name__ == "__main__":
    sys.exit(main())
