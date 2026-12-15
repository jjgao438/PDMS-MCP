# -*- coding: utf-8 -*-
"""MCP-level test of the live backend (requires the addin to be loaded)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mcp_client import Client


def show(name, reply, limit=1200):
    text = reply["result"]["content"][0]["text"] if reply and "result" in reply else str(reply)
    print("=== %s ===" % name)
    print(text[:limit])
    print()


def main():
    c = Client()
    try:
        c.send("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                              "clientInfo": {"name": "t", "version": "0"}})
        c.read()
        c.notify("notifications/initialized")
        show("status", c.call("pdms_status"), 900)
        show("exec live", c.call("pdms_exec", {
            "commands": ["Q PROJECT"], "backend": "live"}))
        show("element live", c.call("pdms_element", {
            "path": "/SAMPLE-ADMIN", "attributes": ["DESC"], "backend": "live"}))
        show("members live", c.call("pdms_members", {
            "path": "/*", "limit": 5, "backend": "live"}))
        show("eval live", c.call("pdms_eval", {
            "expression": "!!CE.NAME", "backend": "live"}))
        show("macro live", c.call("pdms_run_macro", {
            "content": "$P LIVE-HELLO", "backend": "live"}))
    finally:
        c.close()
        err = c.proc.stderr.read().decode("utf-8", "replace")
        print("--- STDERR TAIL ---")
        print(err[-2000:])


if __name__ == "__main__":
    main()
