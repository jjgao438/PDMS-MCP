# -*- coding: utf-8 -*-
"""Test read-only macro with a loop + element error cleanup."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mcp_client import Client

c = Client()
try:
    c.send("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                          "clientInfo": {"name": "t", "version": "0"}})
    c.read(); c.notify("notifications/initialized")
    macro = "$P LOOP-BEGIN\n!n = 0\ndo !m values !!CE.MEMBERS\n  !n = !n + 1\nenddo\n$P LOOP-DONE $!n"
    r = c.call("pdms_run_macro", {"content": macro})
    print("LOOP:", json.dumps(r, ensure_ascii=False)[:1200])
    r = c.call("pdms_element", {"path": "/SAMPLE-ADMIN", "attributes": ["XLEN"]})
    print("ELEMENT:", json.dumps(r, ensure_ascii=False)[:1200])
    r = c.call("pdms_members", {"path": "/SAMPLE-ADMIN"})
    print("NO-MEMBERS:", json.dumps(r, ensure_ascii=False)[:1200])
    r = c.call("pdms_start", {"project": "Sample", "mdb": "/SAMPLE"})
    print("START:", json.dumps(r, ensure_ascii=False)[:600])
    r = c.call("pdms_stop", {})
    print("STOP:", json.dumps(r, ensure_ascii=False)[:600])
finally:
    c.close()
