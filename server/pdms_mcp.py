#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PDMS MCP server (stdio JSON-RPC).

Tools drive a real AVEVA PDMS 12.1 SP4 installation through one of two
backends:

  * tty  - a warm, headless `pdms.bat ... -tty` process (default; no install,
           does not touch the user's open GUI session);
  * live - an optional in-process addin bridge (addin/PDMSMCPAddin.cs) that
           runs commands in the user's already-open session.

The server speaks newline-delimited JSON-RPC 2.0 on stdin/stdout, as required
by the MCP stdio transport.  Nothing except protocol messages may be written
to stdout; logs go to stderr.
"""
from __future__ import annotations

import atexit
import json
import logging
import os
import re
import subprocess
import sys
import time
import traceback
import uuid
from pathlib import Path

# Make sibling modules importable regardless of the process working directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import Config                       # noqa: E402
from knowledge import Knowledge                 # noqa: E402
from live_client import LiveClient, LiveUnavailable  # noqa: E402
from tty_session import (                       # noqa: E402
    ExecResult, TtyError, TtySession, TtyTimeout, _looks_like_write,
)
import pml                                      # noqa: E402

SERVER_NAME = "pdms-mcp"
SERVER_VERSION = "0.1.0"
SUPPORTED_PROTOCOLS = ("2025-06-18", "2025-03-26", "2024-11-05")

CFG = Config()
SESSION = TtySession(CFG)
LIVE = LiveClient(CFG)
KB = Knowledge(CFG)

log = logging.getLogger("pdms_mcp")


# --------------------------------------------------------------------- helpers

def _setup_logging() -> None:
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    level = getattr(logging, (CFG.log_level or "INFO").upper(), logging.INFO)
    logging.basicConfig(
        stream=sys.stderr,
        level=level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


_PROC_CACHE: dict = {"ts": 0.0, "rows": []}


def _pdms_processes(ttl: float = 5.0) -> list[dict]:
    now = time.time()
    if ttl > 0 and now - _PROC_CACHE["ts"] < ttl:
        return _PROC_CACHE["rows"]
    try:
        out = subprocess.run(
            ["tasklist", "/FO", "CSV", "/NH"],
            capture_output=True, text=True, encoding="gbk", errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=10,
        ).stdout
    except Exception:
        return _PROC_CACHE["rows"]
    wanted = {"des.exe", "mon.exe", "dra.exe", "iss.exe", "adm.exe", "lex.exe", "paragon.exe"}
    rows = []
    for line in out.splitlines():
        parts = [p.strip('"') for p in line.split('","')]
        if len(parts) >= 3 and parts[0].lower() in wanted:
            rows.append({"image": parts[0], "pid": parts[1], "memory": parts[4] if len(parts) > 4 else ""})
    _PROC_CACHE["ts"] = now
    _PROC_CACHE["rows"] = rows
    return rows


def _tmp_dir() -> Path:
    p = Path(CFG.work_root, "tmp")
    p.mkdir(parents=True, exist_ok=True)
    return p


def _new_tmp(tag: str, ext: str) -> Path:
    return _tmp_dir() / ("%s-%s-%s.%s" % (
        tag, time.strftime("%Y%m%d-%H%M%S"), uuid.uuid4().hex[:6], ext))


class Backend:
    """Uniform exec surface over the tty session and the live addin bridge."""

    def __init__(self, kind: str):
        self.kind = kind

    def exec(self, commands: list[str], timeout_s: float | None = None,
             allow_write: bool = False) -> ExecResult:
        if self.kind == "live":
            command = "\n".join(commands)
            reply = LIVE.call(
                "exec", timeout=timeout_s, command=command, allow_write=allow_write)
            if not reply.ok and reply.error:
                return ExecResult(
                    ok=False, output=_tail_trim(reply.output), errors=[reply.error],
                    elapsed_ms=reply.elapsed_ms, backend="live")
            # the addin returns its whole console buffer; keep the tail only
            return ExecResult(
                ok=reply.ok, output=_tail_trim(reply.output), errors=[],
                elapsed_ms=reply.elapsed_ms, backend="live")
        return SESSION.execute(commands, timeout=timeout_s, allow_write=allow_write)

    def state(self) -> dict:
        if self.kind == "live":
            return {"backend": "live", "alive": LIVE.available(0.3),
                    "host": CFG.live_host, "port": CFG.live_port}
        return SESSION.state()


def choose_backend(name: str | None) -> Backend:
    name = (name or "auto").strip().lower()
    if name == "live":
        if not LIVE.available(0.8):
            raise TtyError(
                "live 后端不可用：%s:%s 上没有 PDMS MCP 桥。"
                "请先安装 addin（见 addin/README 或 deploy.ps1）并重启 PDMS。"
                % (CFG.live_host, CFG.live_port))
        return Backend("live")
    if name == "tty":
        return Backend("tty")
    if LIVE.available(0.2, ttl=5):
        return Backend("live")
    return Backend("tty")


def _run_macro(backend: Backend, lines: list[str], result_path: str, tag: str,
               timeout_s: float | None, allow_write: bool) -> tuple[ExecResult, dict | None]:
    """Write a GBK macro, run it with $M, return exec result + result file data."""
    mac = _new_tmp(tag, "mac")
    pml.write_macro_file(str(mac), lines, lint=False)
    r = backend.exec(
        ["$M " + pml.pml_path(mac)], timeout_s=timeout_s, allow_write=True)
    data = pml.read_result_file(result_path)
    return r, data


def _macro_read_only(lines: list[str]) -> bool:
    return not any(_looks_like_write(ln) for ln in lines)


def _read_text_file(path: str) -> str:
    raw = Path(path).read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    for enc in ("gbk", "utf-8"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("gbk", "replace")


def _split_lines(text: str) -> list[str]:
    return [ln.rstrip() for ln in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]


def _tail_trim(text: str, limit: int = 4000) -> str:
    """Keep only the tail of a long console dump (complete lines).

    The live addin returns its *whole* console buffer; on failures that buries
    the actual error under megabytes of history.  Errors sit at the end, so a
    line-aligned tail keeps everything relevant at a fraction of the size.
    """
    if not text or len(text) <= limit:
        return text
    cut = text[len(text) - limit:]
    nl = cut.find("\n")
    if nl >= 0:
        cut = cut[nl + 1:]
    return "... [前 %d 字符已裁剪，仅保留尾部]\n%s" % (len(text) - limit, cut)


def _pdms_windows() -> list[dict]:
    """Visible top-level windows of the running PDMS processes (ctypes only)."""
    try:
        import ctypes
        from ctypes import wintypes
    except Exception:
        return []
    pids = set()
    for row in _pdms_processes():
        try:
            pids.add(int(row.get("pid") or 0))
        except (TypeError, ValueError):
            continue
    if not pids:
        return []
    user32 = ctypes.windll.user32
    out: list[dict] = []
    proto = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def _cb(hwnd, lparam):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids and user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(max(1, n + 1))
            user32.GetWindowTextW(hwnd, buf, n + 1)
            out.append({"hwnd": int(hwnd), "pid": pid.value,
                        "title": buf.value or ""})
        return True

    try:
        user32.EnumWindows(proto(_cb), 0)
    except Exception:
        return []
    return out


_MODAL_HINTS = ("CHOOSE", "SPEC", "SELECT", "ALERT", "QUESTION", "SETTINGS",
                "PROPERTIES", "WARNING", "ERROR", "CONFIRM")


def _modal_windows() -> list[dict]:
    """Windows that look like a blocking dialog (modals steal the command
    channel: the macro keeps waiting and every later call times out)."""
    hits = []
    for w in _pdms_windows():
        title = (w.get("title") or "").upper()
        if not title:
            continue
        if any(h in title for h in _MODAL_HINTS) or title.startswith("CHOOSE"):
            hits.append(w)
    return hits


def _send_esc_to_pdms() -> list[dict]:
    """Post WM_KEYDOWN/UP VK_ESCAPE to every visible PDMS window.

    Returns the windows that received it; the caller reports them.  ESC is
    what cancels PDMS modal choosers (measured on CHOOSE FLAN / CHOOSE VALV).
    """
    import ctypes
    user32 = ctypes.windll.user32
    WM_KEYDOWN, WM_KEYUP, VK_ESCAPE = 0x0100, 0x0101, 0x1B
    sent = []
    for w in _pdms_windows():
        try:
            user32.PostMessageW(w["hwnd"], WM_KEYDOWN, VK_ESCAPE, 0)
            user32.PostMessageW(w["hwnd"], WM_KEYUP, VK_ESCAPE, 0)
            sent.append(w)
        except Exception:
            continue
    return sent


def _timeout_hint(exc: Exception) -> str:
    """Append a modal-dialog hint to a timeout error, when one is on screen."""
    try:
        modals = _modal_windows()
    except Exception:
        modals = []
    if not modals:
        return str(exc)
    titles = "；".join("[hwnd=%s] %s" % (m["hwnd"], m["title"]) for m in modals[:5])
    return (
        str(exc) +
        "\n【检测到疑似模态窗口，PDMS 可能正被对话框阻塞】：" + titles +
        "。可调用 pdms_esc 发送 ESC 取消后重试。")


# ----------------------------------------------------------------------- tools

TOOLS: list[dict] = []


def tool(name: str, description: str, schema: dict):
    def deco(fn):
        TOOLS.append({"name": name, "description": description, "inputSchema": schema,
                      "_fn": fn})
        return fn
    return deco


_OBJ = {"type": "object", "properties": {}, "additionalProperties": False}
_BACKEND_PROP = {
    "type": "string", "enum": ["auto", "tty", "live"], "default": "auto",
    "description": "auto=优先用 live 桥，没有则用无头 tty 会话",
}


@tool("pdms_status",
      "查看 PDMS MCP 的配置、会话状态、live 桥可用性和本机 PDMS 进程。",
      dict(_OBJ))
def t_status(args: dict) -> dict:
    return {
        "config": {
            "pdms_dir": CFG.pdms_dir,
            "project": CFG.project,
            "module": CFG.module,
            "mdb": CFG.mdb,
            "userpass": CFG.userpass.split("/")[0] + "/***",
            "allow_write_default": CFG.allow_write,
            "work_root": CFG.work_root,
            "knowledge_dir": CFG.knowledge_dir,
            "knowledge_roots": CFG.knowledge_roots,
        },
        "tty": SESSION.state(),
        "live": {"host": CFG.live_host, "port": CFG.live_port,
                 "available": LIVE.available(0.3, ttl=2)},
        "pdms_processes": _pdms_processes(),
        "knowledge": {"available": KB.available, "files": len(KB._files),
                      "roots": KB.roots},
        "config_problems": CFG.validate(),
    }


@tool("pdms_start",
      "启动或重启无头 PDMS 会话；可临时覆盖项目/用户/MDB/模块。",
      {"type": "object", "properties": {
          "project": {"type": "string", "description": "项目名，如 Sample"},
          "userpass": {"type": "string", "description": "用户/密码，如 SAMPLE/SAMPLE"},
          "mdb": {"type": "string", "description": "MDB，如 /SAMPLE"},
          "module": {"type": "string", "description": "模块，如 Design / Paragon"},
      }, "additionalProperties": False})
def t_start(args: dict) -> dict:
    global SESSION
    overrides = {k: args[k] for k in ("project", "userpass", "mdb", "module") if args.get(k)}
    if overrides:
        SESSION.stop()
        for k, v in overrides.items():
            setattr(CFG, k, v)
        SESSION = TtySession(CFG)
    else:
        SESSION.ensure_started()
    SESSION.ensure_started()
    return SESSION.state()


@tool("pdms_stop",
      "停止无头 PDMS 会话（释放 license 与数据库会话）。",
      dict(_OBJ))
def t_stop(args: dict) -> dict:
    SESSION.stop()
    return SESSION.state()


@tool("pdms_exit",
      "正常退出 PDMS 会话：savework → unclaim all → writeSessionFile → FINISH。"
      "tty 会话会等待进程退出，live 会话会等待桥断开；默认 save=true。",
      {"type": "object", "properties": {
          "backend": _BACKEND_PROP,
          "save": {"type": "boolean", "default": True,
                   "description": "退出前执行 savework + unclaim all"},
          "timeout_s": {"type": "number", "default": 30,
                        "description": "等待 FINISH 的秒数"},
      }, "additionalProperties": False})
def t_exit(args: dict) -> dict:
    backend = choose_backend(args.get("backend"))
    timeout_s = float(args.get("timeout_s", 30))
    save = bool(args.get("save", True))
    steps: list[dict] = []
    if save:
        for cmd in ("savework", "unclaim all"):
            try:
                r = backend.exec([cmd], timeout_s=timeout_s, allow_write=True)
                steps.append({"step": cmd, "ok": r.ok, "errors": r.errors})
            except Exception as exc:
                steps.append({"step": cmd, "ok": False, "errors": [str(exc)]})
    if backend.kind == "live":
        # The live addin mirrors the tty guard and rejects a bare FINISH
        # command. Run the exit inside a macro instead: $M is not the
        # intercepted line and executes in the Design command context.
        mac = _new_tmp("exit", "mac")
        mac.write_text("call !!writeSessionFile()\nFINISH\n", encoding="gbk")
        cmd = "$M '" + str(mac).replace("\\", "/") + "'"
        try:
            r = backend.exec([cmd], timeout_s=min(timeout_s, 10),
                             allow_write=True)
            steps.append({"step": "macro writeSessionFile+FINISH",
                          "ok": r.ok, "errors": r.errors})
        except Exception as exc:
            # FINISH normally drops the live bridge; that is expected.
            steps.append({"step": "macro writeSessionFile+FINISH",
                          "ok": False, "errors": [str(exc)]})
        closed = False
        deadline = time.time() + max(5.0, timeout_s)
        while time.time() < deadline:
            time.sleep(0.5)
            if not LIVE.available(0.2, ttl=2):
                closed = True
                break
        return {"ok": closed, "backend": "live", "closed": closed,
                "steps": steps}
    res = SESSION.finish(timeout=timeout_s)
    steps.append({"step": "call !!writeSessionFile() + FINISH",
                  "ok": bool(res.get("exited")), "errors": []})
    return {"ok": bool(res.get("exited")), "backend": "tty",
            "closed": bool(res.get("exited")), "steps": steps,
            "session": res}


@tool("pdms_exec",
      "在 PDMS 中执行一条或多条 PML 语句，返回控制台输出与错误行。"
      "默认只读；写入需 allow_write=true。",
      {"type": "object", "properties": {
          "commands": {
              "oneOf": [{"type": "string"}, {"type": "array", "items": {"type": "string"}}],
              "description": "PML 语句，字符串或字符串数组（每项一行）",
          },
          "timeout_s": {"type": "number", "description": "超时秒数，默认 120"},
          "allow_write": {"type": "boolean", "default": False,
                          "description": "允许执行可能修改数据的语句"},
          "backend": _BACKEND_PROP,
      }, "required": ["commands"], "additionalProperties": False})
def t_exec(args: dict) -> dict:
    cmds = args["commands"]
    if isinstance(cmds, str):
        s = cmds.strip()
        # clients sometimes hand the JSON array over as a literal string;
        # executing '["cmd1", "cmd2"]' as one PML line is never intended
        if s.startswith("[") and s.endswith("]"):
            try:
                parsed = json.loads(s)
                if isinstance(parsed, list):
                    cmds = [str(x) for x in parsed]
            except ValueError:
                pass
        if isinstance(cmds, str):
            cmds = [cmds]
    else:
        cmds = [str(c) for c in cmds]
    backend = choose_backend(args.get("backend"))
    try:
        r = backend.exec(cmds, timeout_s=args.get("timeout_s"),
                         allow_write=bool(args.get("allow_write")))
    except LiveUnavailable:
        if (args.get("backend") or "auto").lower() != "auto":
            raise
        r = Backend("tty").exec(cmds, timeout_s=args.get("timeout_s"),
                                allow_write=bool(args.get("allow_write")))
    except TtyTimeout as exc:
        raise TtyTimeout(_timeout_hint(exc)) from None
    out = r.as_dict()
    out["error_details"] = pml.extract_errors(r.output)
    return out


@tool("pdms_eval",
      "求值一个 PML 表达式并返回值（标量；DBREF 请用 pdms_element）。",
      {"type": "object", "properties": {
          "expression": {"type": "string", "description": "PML 表达式，如 !!CE.NAME 或 1+2"},
          "timeout_s": {"type": "number"},
          "backend": _BACKEND_PROP,
      }, "required": ["expression"], "additionalProperties": False})
def t_eval(args: dict) -> dict:
    expr = str(args["expression"]).strip()
    if not expr or "\n" in expr or "\r" in expr:
        raise ValueError("表达式为空或包含换行。")
    if any(tok in expr.upper() for tok in (
            ".DELETE(", ".CREATE(", ".MODIFY(", ".SET(", ".UNCLAIM(", ".CLAIM(")):
        raise ValueError("表达式包含可能修改数据的方法调用；请用 pdms_exec + allow_write。")
    # PML parses `1+2` as 1 (silently!) and rejects `(1+2)`; operators need
    # spaces on both sides.  Refuse ambiguous input instead of returning a
    # wrong value.  Unary minus (`-1`) stays legal because it has no operand
    # on its left.
    if (re.search(r"[\w\)\]][+\-*/]", expr) or
            re.search(r"[\w\)\]]\s*[+\-*/][\w\(\[]", expr)):
        raise ValueError(
            "PML 要求运算符两侧有空格（本机实测 1+2 会被解析成 1）。"
            "请写成 1 + 2 这种形式。")
    backend = choose_backend(args.get("backend"))
    marker = "MCP" + uuid.uuid4().hex[:10]
    res = _new_tmp("eval", "txt")
    lines = pml.build_eval_macro(expr, str(res), marker)
    r, data = _run_macro(backend, lines, str(res), "eval", args.get("timeout_s"), allow_write=True)
    if data and data.get("VAL"):
        return {"ok": True, "value": data["VAL"][0], "backend": backend.kind,
                "errors": r.errors}
    return {"ok": False, "value": None, "backend": backend.kind,
            "errors": r.errors or ["表达式求值失败或返回了不可转字符串的值。"],
            "output": r.output}


@tool("pdms_element",
      "读取一个 PDMS 元素的类型、名称、宿主与指定属性（只读）。",
      {"type": "object", "properties": {
          "path": {"type": "string", "description": "元素路径，如 /SAMPLE-ADMIN 或 /*"},
          "attributes": {"type": "array", "items": {"type": "string"},
                         "description": "要读取的属性名，如 [\"XLEN\",\"YLEN\"]"},
          "timeout_s": {"type": "number"},
          "backend": _BACKEND_PROP,
      }, "required": ["path"], "additionalProperties": False})
def t_element(args: dict) -> dict:
    path = str(args["path"])
    backend = choose_backend(args.get("backend"))
    marker = "MCP" + uuid.uuid4().hex[:10]
    res = _new_tmp("element", "txt")
    lines = pml.build_element_macro(path, str(res), marker, args.get("attributes"))
    r, data = _run_macro(backend, lines, str(res), "element", args.get("timeout_s"), allow_write=True)
    parsed = pml.parse_element_result(data)
    # drop the derivative "Variable !V100 does not exist" lines; the primary
    # "does not have attribute X" message is already in the list
    errors = [e for e in r.errors if not re.search(r"Variable !V\d+ does not exist", e)]
    if not parsed.get("found"):
        return {"found": False, "pdms_path": path, "backend": backend.kind,
                "errors": errors or ["元素不存在或无法解析。"]}
    parsed.update({"pdms_path": path, "backend": backend.kind, "errors": errors})
    return parsed


@tool("pdms_members",
      "列出元素的直接成员（类型 + 名称），只读。",
      {"type": "object", "properties": {
          "path": {"type": "string", "description": "元素路径，如 /*"},
          "limit": {"type": "integer", "default": 500, "description": "最多返回多少个成员"},
          "timeout_s": {"type": "number"},
          "backend": _BACKEND_PROP,
      }, "required": ["path"], "additionalProperties": False})
def t_members(args: dict) -> dict:
    path = str(args["path"])
    limit = int(args.get("limit") or 500)
    backend = choose_backend(args.get("backend"))
    marker = "MCP" + uuid.uuid4().hex[:10]
    res = _new_tmp("members", "txt")
    lines = pml.build_members_macro(path, str(res), marker)
    r, data = _run_macro(backend, lines, str(res), "members", args.get("timeout_s"), allow_write=True)
    parsed = pml.parse_members_result(data)
    if not parsed.get("found"):
        return {"found": False, "pdms_path": path, "backend": backend.kind,
                "errors": r.errors or ["元素不存在或无法解析。"]}
    members = parsed.get("members", [])
    truncated = len(members) > limit
    parsed["members"] = members[:limit]
    parsed["truncated"] = truncated
    parsed.update({"pdms_path": path, "backend": backend.kind, "errors": r.errors})
    return parsed


@tool("pdms_query",
      "批量读取元件/成员的指定属性，返回结构化 JSON（一次宏往返，替代 dump-到文件）。"
      "path 可带 .members[N] 后缀；不传 indices 时查询元件本身。只读。",
      {"type": "object", "properties": {
          "path": {"type": "string",
                   "description": "元素路径，如 /PIPE1/BRAN1 或 /PIPE1/BRAN1（配 indices）"},
          "indices": {"type": "array", "items": {"type": "integer"},
                      "description": "成员序号列表（1 起）；省略=查元件本身"},
          "attrs": {"type": "array", "items": {"type": "string"},
                    "description": "属性名列表，如 [\"TYPE\",\"PDIR\",\"ARRIVE\",\"POSITION\"]"},
          "timeout_s": {"type": "number"},
          "backend": _BACKEND_PROP,
      }, "required": ["path", "attrs"], "additionalProperties": False})
def t_query(args: dict) -> dict:
    path = str(args["path"])
    attrs = [str(a) for a in (args.get("attrs") or [])]
    if not attrs:
        raise ValueError("attrs 不能为空。")
    indices = [int(n) for n in (args.get("indices") or []) if str(n).strip()]
    backend = choose_backend(args.get("backend"))
    marker = "MCP" + uuid.uuid4().hex[:10]
    res = _new_tmp("query", "txt")
    lines = pml.build_query_macro(path, indices, attrs, str(res), marker)
    r, data = _run_macro(backend, lines, str(res), "query",
                         args.get("timeout_s"), allow_write=True)
    parsed = pml.parse_query_result(data)
    if not parsed.get("found"):
        return {"found": False, "pdms_path": path, "backend": backend.kind,
                "errors": r.errors or ["元素不存在或无法解析。"],
                "error_details": pml.extract_errors(r.output)}
    parsed.update({"pdms_path": path, "backend": backend.kind, "errors": r.errors,
                   "error_details": pml.extract_errors(r.output)})
    return parsed


@tool("pdms_esc",
      "向本机所有可见 PDMS 窗口发送 ESC（取消模态选择框/对话框）。"
      "当 pdms_exec/run_macro 超时且提示有模态窗口时用它解锁。",
      {"type": "object", "properties": {
          "confirm": {"type": "boolean", "default": True,
                      "description": "先列出窗口再发送（false=直接发送）"},
      }, "additionalProperties": False})
def t_esc(args: dict) -> dict:
    windows = _pdms_windows()
    if bool(args.get("confirm", True)):
        return {"ok": True, "sent": False, "windows": windows,
                "hint": "确认无误后用 confirm=false 重发以实际发送 ESC。"}
    sent = _send_esc_to_pdms()
    return {"ok": True, "sent": True, "windows_sent": sent,
            "hint": "ESC 已发送；若仍有窗口请人工确认。"}


@tool("pdms_run_macro",
      "运行 PDMS 宏（.mac）：可给现有文件路径或内联内容。默认只读，写入需 allow_write=true。",
      {"type": "object", "properties": {
          "path": {"type": "string", "description": "现有宏文件路径"},
          "content": {"type": "string", "description": "内联宏内容（多行）"},
          "timeout_s": {"type": "number"},
          "allow_write": {"type": "boolean", "default": False},
          "force": {"type": "boolean", "default": False,
                    "description": "忽略 lint 的 error 级问题"},
          "backend": _BACKEND_PROP,
      }, "additionalProperties": False})
def t_run_macro(args: dict) -> dict:
    if not args.get("path") and not args.get("content"):
        raise ValueError("必须提供 path 或 content。")
    if args.get("path"):
        path = str(args["path"])
        if not Path(path).is_file():
            raise ValueError("宏文件不存在：%s" % path)
        text = _read_text_file(path)
        issues = pml.lint_pml(text, filename=path)
        lines = _split_lines(text)
        mac_path = path
    else:
        lines = _split_lines(str(args["content"]))
        issues = pml.lint_pml("\n".join(lines))
        mac_path = None
    if pml.has_errors(issues) and not args.get("force"):
        return {"ok": False, "lint": [i.as_dict() for i in issues],
                "errors": ["宏未通过静态检查；修正后重试，或传 force=true。"]}
    read_only = _macro_read_only([ln for ln in lines if ln.strip()])
    if not read_only and not args.get("allow_write"):
        return {"ok": False, "lint": [i.as_dict() for i in issues],
                "errors": ["宏包含可能修改数据的语句；确需执行请传 allow_write=true。"]}
    backend = choose_backend(args.get("backend"))
    if mac_path is None:
        mac_path = str(_new_tmp("macro", "mac"))
        pml.write_macro_file(mac_path, lines, lint=False)
    try:
        r = backend.exec(["$M " + pml.pml_path(mac_path)],
                         timeout_s=args.get("timeout_s"), allow_write=True)
    except TtyTimeout as exc:
        raise TtyTimeout(_timeout_hint(exc)) from None
    out = r.as_dict()
    out["lint"] = [i.as_dict() for i in issues]
    out["macro"] = mac_path
    out["error_details"] = pml.extract_errors(r.output)
    return out


@tool("pml_lint",
      "静态检查 PML 代码/宏文件（编码、Handle Any、MATCH、非法转义、块配对等）。",
      {"type": "object", "properties": {
          "code": {"type": "string", "description": "PML 代码文本"},
          "path": {"type": "string", "description": "宏文件路径（会额外检查编码/行尾）"},
          "check_encoding": {"type": "boolean", "default": True},
      }, "additionalProperties": False})
def t_lint(args: dict) -> dict:
    if not args.get("code") and not args.get("path"):
        raise ValueError("必须提供 code 或 path。")
    if args.get("path"):
        path = str(args["path"])
        text = _read_text_file(path)
        issues = pml.lint_pml(text, filename=path,
                              check_encoding=bool(args.get("check_encoding", True)))
    else:
        issues = pml.lint_pml(str(args["code"]),
                              check_encoding=bool(args.get("check_encoding", True)))
    return {"ok": not pml.has_errors(issues),
            "issues": [i.as_dict() for i in issues]}


@tool("pml_write_macro",
      "把一组 PML 语句写成 PDMS 可读的 GBK+CRLF 宏文件。",
      {"type": "object", "properties": {
          "path": {"type": "string", "description": "输出 .mac 路径"},
          "lines": {"type": "array", "items": {"type": "string"}},
          "content": {"type": "string", "description": "多行内容（与 lines 二选一）"},
          "force": {"type": "boolean", "default": False},
      }, "required": ["path"], "additionalProperties": False})
def t_write_macro(args: dict) -> dict:
    path = str(args["path"])
    if args.get("lines"):
        lines = [str(x) for x in args["lines"]]
    elif args.get("content"):
        lines = _split_lines(str(args["content"]))
    else:
        raise ValueError("必须提供 lines 或 content。")
    issues = pml.write_macro_file(path, lines, lint=True, force=bool(args.get("force")))
    return {"ok": True, "path": path, "bytes": Path(path).stat().st_size,
            "issues": [i.as_dict() for i in issues]}


@tool("pdms_knowledge",
      "在 PDMS/PML 知识库里检索命令词、写法、报错与规则。"
      "默认同时搜索工作区 knowledge/（实测命令问答）与 aveva-dev references。",
      {"type": "object", "properties": {
          "query": {"type": "string", "description": "关键词或正则"},
          "limit": {"type": "integer", "default": 8},
          "regex": {"type": "boolean", "default": False},
      }, "required": ["query"], "additionalProperties": False})
def t_knowledge(args: dict) -> dict:
    hits = KB.search(str(args["query"]), limit=int(args.get("limit") or 8),
                     use_regex=bool(args.get("regex")))
    return {"available": KB.available, "root": KB.root, "roots": KB.roots,
            "count": len(hits), "hits": hits}


@tool("pdms_projects",
      "列出本机 PDMS 项目目录与 MDB 线索（只读文件系统，不启动 PDMS）。",
      dict(_OBJ))
def t_projects(args: dict) -> dict:
    projects = []
    for root in CFG.project_dirs():
        p = Path(root)
        if not p.is_dir():
            continue
        for child in sorted(p.iterdir()):
            if child.is_dir():
                projects.append({"name": child.name, "path": str(child)})
    return {"project_dirs": CFG.project_dirs(), "projects": projects}


TOOL_MAP = {t["name"]: t["_fn"] for t in TOOLS}
TOOL_SPECS = [{k: v for k, v in t.items() if not k.startswith("_")} for t in TOOLS]


# ------------------------------------------------------------------- JSON-RPC

def _send(obj: dict) -> None:
    data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    sys.stdout.buffer.write(data + b"\n")
    sys.stdout.buffer.flush()


def _result(msg_id, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def _error(msg_id, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}


def _handle_tool_call(msg_id, params: dict) -> dict:
    name = params.get("name")
    args = params.get("arguments") or {}
    fn = TOOL_MAP.get(name)
    if fn is None:
        return _error(msg_id, -32602, "未知工具：%s" % name)
    try:
        payload = fn(args)
        text = json.dumps(payload, ensure_ascii=False, indent=2)
        is_error = bool(isinstance(payload, dict) and payload.get("ok") is False)
        return _result(msg_id, {
            "content": [{"type": "text", "text": text}],
            "isError": is_error,
        })
    except (TtyError, TtyTimeout, LiveUnavailable, ValueError) as exc:
        log.warning("tool %s failed: %s", name, exc)
        msg = str(exc)
        if isinstance(exc, TtyTimeout):
            msg = _timeout_hint(exc)
        return _result(msg_id, {
            "content": [{"type": "text", "text": "ERROR: %s" % msg}],
            "isError": True,
        })
    except Exception as exc:  # pragma: no cover - defensive
        log.error("tool %s crashed:\n%s", name, traceback.format_exc())
        return _result(msg_id, {
            "content": [{"type": "text", "text": "INTERNAL ERROR: %s" % exc}],
            "isError": True,
        })


def handle_message(msg: dict) -> dict | None:
    method = msg.get("method")
    msg_id = msg.get("id")
    params = msg.get("params") or {}

    if method == "initialize":
        requested = params.get("protocolVersion") or ""
        version = requested if requested in SUPPORTED_PROTOCOLS else SUPPORTED_PROTOCOLS[-1]
        return _result(msg_id, {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            "instructions": (
                "PDMS MCP：用 pdms_exec / pdms_eval / pdms_element / pdms_members 驱动 "
                "PDMS 12.1 SP4。默认走无头 tty 会话，不干扰已打开的 GUI 会话；"
                "默认只读，写入必须显式 allow_write=true。"),
        })
    if method in ("notifications/initialized", "initialized"):
        return None
    if method == "ping":
        return _result(msg_id, {})
    if method == "tools/list":
        return _result(msg_id, {"tools": TOOL_SPECS})
    if method == "tools/call":
        return _handle_tool_call(msg_id, params)
    if method == "resources/list":
        return _result(msg_id, {"resources": []})
    if method == "prompts/list":
        return _result(msg_id, {"prompts": []})
    if method == "logging/setLevel":
        return _result(msg_id, {})
    if method in ("shutdown", "exit"):
        return _result(msg_id, {})
    if msg_id is None:
        return None  # unknown notification: ignore
    return _error(msg_id, -32601, "Method not found: %s" % method)


def main() -> int:
    _setup_logging()
    log.info("%s %s starting (pdms_dir=%s)", SERVER_NAME, SERVER_VERSION, CFG.pdms_dir)
    problems = CFG.validate()
    if problems:
        log.warning("configuration problems: %s", problems)
    stdin = sys.stdin.buffer
    while True:
        try:
            line = stdin.readline()
        except KeyboardInterrupt:
            break
        if not line:
            break
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line.decode("utf-8", "replace"))
        except Exception as exc:
            log.warning("bad JSON-RPC line: %s", exc)
            _send(_error(None, -32700, "Parse error"))
            continue
        if not isinstance(msg, dict):
            _send(_error(None, -32600, "Invalid Request"))
            continue
        try:
            reply = handle_message(msg)
        except Exception as exc:  # pragma: no cover
            log.error("handler crashed:\n%s", traceback.format_exc())
            reply = _error(msg.get("id"), -32603, "Internal error: %s" % exc)
        if reply is not None:
            _send(reply)
    log.info("stdin closed, shutting down")
    SESSION.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
