# -*- coding: utf-8 -*-
"""MCP-level test of the tty backend (explicit backend=tty)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mcp_client import Client


def show(name, reply, limit=900):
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
        show("exec tty", c.call("pdms_exec", {
            "commands": ["Q PROJECT"], "backend": "tty"}))
        show("element tty", c.call("pdms_element", {
            "path": "/SAMPLE-ADMIN", "attributes": ["DESC"], "backend": "tty"}))
        show("members tty", c.call("pdms_members", {
            "path": "/*", "limit": 3, "backend": "tty"}))
        show("eval tty", c.call("pdms_eval", {
            "expression": "1 + 2", "backend": "tty"}))
    finally:
        c.close()
        err = c.proc.stderr.read().decode("utf-8", "replace")
        print("--- STDERR TAIL ---")
        print(err[-1500:])


if __name__ == "__main__":
    main()
