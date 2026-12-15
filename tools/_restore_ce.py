# -*- coding: utf-8 -*-
"""恢复 live 会话的 CE 到实测前的元素（RTORUS of /ATTRTEST/ZONE/E/S）。"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))

from mcp_client import Client  # noqa: E402


def payload(reply):
    try:
        return json.loads(reply["result"]["content"][0]["text"])
    except Exception:
        return reply


def main():
    c = Client(env={"PDMS_MCP_LOG_LEVEL": "WARNING"})
    try:
        c.send("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                              "clientInfo": {"name": "restore", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")

        e = payload(c.call("pdms_members", {"path": "/ATTRTEST/ZONE/E", "limit": 10,
                                            "backend": "live"}))
        print("E 成员:", [(m["type"], m["name"]) for m in e.get("members") or []])
        sub = next((m["name"] for m in (e.get("members") or [])
                    if m["type"].startswith("SUBE")), None)
        if not sub:
            print("没找到 SUBEQUIPMENT")
            return
        s = payload(c.call("pdms_members", {"path": sub, "limit": 10, "backend": "live"}))
        print("S 成员:", [(m["type"], m["name"]) for m in s.get("members") or []])
        kids = s.get("members") or []
        target = kids[0]["name"] if kids else sub
        r = payload(c.call("pdms_exec", {"commands": ["!!CE = " + target],
                                         "backend": "live"}))
        print("恢复 CE ->", target, ":", json.dumps(r, ensure_ascii=False)[:200])
        print("Q CE:", json.dumps(payload(c.call("pdms_exec", {
            "commands": ["Q CE"], "backend": "live"})), ensure_ascii=False)[:300])
    finally:
        c.close()


if __name__ == "__main__":
    main()
