# -*- coding: utf-8 -*-
"""End-to-end tool tests against the real PDMS -tty session."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mcp_client import Client


def show(name, reply, limit=1600):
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

        show("element /SAMPLE-ADMIN", c.call("pdms_element", {
            "path": "/SAMPLE-ADMIN", "attributes": ["XLEN", "YLEN", "DESC"]}))
        show("members /* limit 5", c.call("pdms_members", {"path": "/*", "limit": 5}))
        show("eval 1 + 2", c.call("pdms_eval", {"expression": "1 + 2"}))
        show("eval !!CE.NAME", c.call("pdms_eval", {"expression": "!!CE.NAME"}))
        show("eval ambiguous 1+2", c.call("pdms_eval", {"expression": "1+2"}))
        show("exec write blocked", c.call("pdms_exec", {
            "commands": ["NEW EQUI /MCPTEST"]}))
        show("macro read-only", c.call("pdms_run_macro", {
            "content": "$P HELLO-FROM-MCP"}))
        show("macro write blocked", c.call("pdms_run_macro", {
            "content": "NEW EQUI /MCPTEST"}))
        show("knowledge", c.call("pdms_knowledge", {"query": "PCON", "limit": 3}), 1200)
        show("projects", c.call("pdms_projects"), 800)
    finally:
        c.close()
        err = c.proc.stderr.read().decode("gbk", "replace")
        print("--- STDERR TAIL ---")
        print(err[-2500:])


if __name__ == "__main__":
    main()
