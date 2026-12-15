# -*- coding: utf-8 -*-
"""Register (or unregister) the PDMS MCP server in ZCode's config.json.

  python register_mcp.py            # add/update the "pdms" server
  python register_mcp.py --remove   # remove it
  python register_mcp.py --dry-run  # print the entry only

The original config is copied to config.json.bak_pdmsmcp_<timestamp> first.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
SERVER = HERE / "server" / "pdms_mcp.py"
PYTHON = sys.executable
CONFIG = Path(os.environ.get("USERPROFILE", str(Path.home()))) / ".zcode" / "cli" / "config.json"


def entry() -> dict:
    return {
        "command": PYTHON,
        "args": ["-u", "-I", str(SERVER)],
        "env": {
            "PDMS_MCP_PDMS_DIR": r"D:\AVEVA\Plant\PDMS12.1.SP4",
            "PDMS_MCP_PROJECT": "Sample",
            "PDMS_MCP_USERPASS": "SAMPLE/SAMPLE",
            "PDMS_MCP_MDB": "/SAMPLE",
            "PDMS_MCP_MODULE": "Design",
            "PDMS_MCP_LOG_LEVEL": "INFO",
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--remove", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if args.dry_run:
        print(json.dumps({"pdms": entry()}, ensure_ascii=False, indent=2))
        return 0
    if not CONFIG.is_file():
        print("ERROR: 找不到 %s" % CONFIG)
        return 1
    data = json.loads(CONFIG.read_text(encoding="utf-8"))
    servers = data.setdefault("mcp", {}).setdefault("servers", {})
    if args.remove:
        if "pdms" not in servers:
            print("配置里没有 pdms 条目。")
            return 0
        bak = CONFIG.with_name(CONFIG.name + ".bak_pdmsmcp_" + time.strftime("%Y%m%d_%H%M%S"))
        shutil.copy2(CONFIG, bak)
        del servers["pdms"]
        CONFIG.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        print("已移除 pdms；备份: %s" % bak)
        return 0

    bak = CONFIG.with_name(CONFIG.name + ".bak_pdmsmcp_" + time.strftime("%Y%m%d_%H%M%S"))
    shutil.copy2(CONFIG, bak)
    servers["pdms"] = entry()
    CONFIG.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print("已写入 %s" % CONFIG)
    print("备份: %s" % bak)
    print(json.dumps({"pdms": entry()}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
