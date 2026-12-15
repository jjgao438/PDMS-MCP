# -*- coding: utf-8 -*-
"""Build a Minecraft-style Steve model in the live PDMS session via the MCP server.

Usage:
    python -I tools/build_steve.py

Scale: 1 Minecraft pixel = 50 mm.  Total height = 32 px = 1600 mm.
The macro is written as GBK+CRLF to macros/steve.mac, then run with $M.
A MARKDB undo point is created first; nothing is saved.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from mcp_client import Client  # noqa: E402

PX = 50  # mm per Minecraft pixel


def call(c: Client, name: str, args: dict) -> dict:
    reply = c.call(name, args)
    text = reply["result"]["content"][0]["text"]
    try:
        data = json.loads(text)
    except Exception:
        data = {"raw": text}
    data["_isError"] = reply["result"].get("isError", False)
    return data


def find_site(c: Client) -> str:
    """Walk the CE owner chain and return the first SITE ancestor's name."""
    for depth in range(1, 7):
        expr = "!!CE" + ".OWNER" * depth + ".NAME"
        r = call(c, "pdms_eval", {"expression": expr, "backend": "live"})
        if r.get("ok") and r.get("value"):
            # ask for the type at the same depth
            rt = call(c, "pdms_eval",
                      {"expression": "!!CE" + ".OWNER" * depth + ".TYPE",
                       "backend": "live"})
            typ = (rt.get("value") or "").strip()
            print("  ancestor %d: %-24s type=%s" % (depth, r["value"], typ))
            if typ == "SITE":
                return r["value"]
    return ""


BOXES = [
    # name, xlen, ylen, zlen, e, n, u   (POSITION is the geometric centre)
    ("LEG-L",    200, 200, 600, -100,   0, 300),
    ("LEG-R",    200, 200, 600,  100,   0, 300),
    ("BODY",     400, 200, 600,    0,   0, 900),
    ("ARM-L",    200, 200, 600, -300,   0, 900),
    ("ARM-R",    200, 200, 600,  300,   0, 900),
    ("HEAD",     400, 400, 400,    0,   0, 1400),
    ("HAIR-TOP", 400, 400,  50,    0,   0, 1575),
    ("HAIR-BACK",400,  20, 400,    0, 190, 1400),
    ("EYE-L",    100,  10, 100, -100,-205, 1450),
    ("EYE-R",    100,  10, 100,  100,-205, 1450),
    ("PUPIL-L",   50,   2,  50, -100,-211, 1450),
    ("PUPIL-R",   50,   2,  50,  100,-211, 1450),
    ("MOUTH",    150,  10,  50,    0,-205, 1300),
]


def build_macro(site: str, zone: str) -> list[str]:
    lines = [
        "$S-",
        "MARKDB 'MCP Steve model'",
        "SITE",
        "NEW ZONE " + zone,
        "  NEW STRU /STEVE",
    ]
    for name, xl, yl, zl, e, n, u in BOXES:
        lines.append(
            "    NEW BOX /%s XLEN %d YLEN %d ZLEN %d POSITION E %d N %d U %d"
            % (name, xl, yl, zl, e, n, u))
        lines.append("    END")
    lines += ["  END", "END", "$S+"]
    return lines


def main() -> int:
    c = Client()
    try:
        c.send("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                              "clientInfo": {"name": "build-steve", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")

        st = call(c, "pdms_status", {})
        print("live available:", st.get("live", {}).get("available"))
        print("ancestor chain:")
        site = find_site(c)
        if not site:
            print("ERROR: 找不到 SITE 祖先")
            return 1
        print("site:", site)

        zone = "/STEVE"
        existing = call(c, "pdms_element", {"path": site + zone, "backend": "live"})
        if existing.get("found"):
            zone = "/STEVE-" + time.strftime("%H%M%S")
            print("zone /STEVE 已存在，改用", zone)
        stru_path = site + zone + "/STEVE"

        lines = build_macro(site, zone)
        mac = ROOT / "macros" / "steve.mac"
        w = call(c, "pml_write_macro", {"path": str(mac), "lines": lines})
        print("macro written:", w.get("path"), "bytes=", w.get("bytes"))
        if w.get("_isError"):
            print("lint failed:", json.dumps(w, ensure_ascii=False)[:1200])
            return 1

        run = call(c, "pdms_run_macro",
                   {"path": str(mac), "allow_write": True, "backend": "live"})
        print("run ok:", run.get("ok"), "errors:", run.get("errors"))
        print("run output:", (run.get("output") or "")[:1500])

        mem = call(c, "pdms_members", {"path": stru_path, "limit": 50, "backend": "live"})
        print("stru:", stru_path, "found:", mem.get("found"), "count:", mem.get("count"))
        for m in mem.get("members", []):
            print("   %-6s %s" % (m.get("type"), m.get("name")))
        return 0 if mem.get("found") else 2
    finally:
        c.close()


if __name__ == "__main__":
    sys.exit(main())
