# -*- coding: utf-8 -*-
"""Persistent headless PDMS session over the -tty front end.

Verified channel on this machine (2026-09-22, re-verified 2026-11-17):
    pdms.bat <module> <project> <user>/<pass> /<MDB> -tty
  * the module name must be the FIRST argument (project first starts mon and
    des dies with "Unable to open communications file");
  * commands arrive on stdin, one per line;
  * closing stdin ends the session (PDMS_EXIT, exit code 0);
  * stdout carries the whole session log, including "$P" output and PDMS
    error text.  Redirecting stdout to a FILE works; RedirectStandardOutput
    does not capture des.exe (measured), so this class always redirects to a
    file and tails it.
"""
from __future__ import annotations

import atexit
import logging
import os
import re
import subprocess
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from config import Config

log = logging.getLogger("pdms_mcp.tty")

# \x01PDMS_ECHO\x01, \x01PDMS_NOECHO\x01, \x01PDMS_SHOWCONSOLE\x01, ...
_CTRL_RE = re.compile(r"\x01PDMS_[A-Z_]+\x01")
_ERR_RE = re.compile(r"\(\d+,\d+\)")

# statement prefixes that are unambiguously read-only
_READ_PREFIXES = ("Q ", "QUERY ", "SHOW ", "LIST ", "$P ")
_CONTROL_PREFIXES = (
    "DO ", "ENDDO", "IF ", "ELSE", "ELSEIF", "ENDIF", "HANDLE", "ENDHANDLE",
    "SKIP", "RETURN", "BREAK", "CONTINUE", "--",
)
_MUTATING_CALLS = (
    ".DELETE(", ".CREATE(", ".MODIFY(", ".SET(", ".UNCLAIM(", ".CLAIM(",
    ".PURGE(", ".EXPUNGE(", ".ADD(", ".REMOVE(",
)


def _looks_like_write(command: str) -> bool:
    u = command.strip().upper()
    if not u:
        return False
    if u.startswith(_READ_PREFIXES):
        return False
    if u.startswith(_CONTROL_PREFIXES) or u.startswith("!"):
        # assignments and conditions may still call mutating methods
        return any(tok in u for tok in _MUTATING_CALLS)
    return True


@dataclass
class ExecResult:
    ok: bool
    output: str = ""
    raw: str = ""
    errors: list[str] = field(default_factory=list)
    elapsed_ms: int = 0
    backend: str = "tty"
    truncated: bool = False

    def as_dict(self) -> dict:
        return {
            "ok": self.ok,
            "output": self.output,
            "errors": self.errors,
            "elapsed_ms": self.elapsed_ms,
            "backend": self.backend,
            "truncated": self.truncated,
        }


class TtyError(RuntimeError):
    pass


class TtyTimeout(TtyError):
    pass


def strip_control(text: str) -> str:
    """Remove PDMS console control tokens and normalise CR CR LF."""
    text = _CTRL_RE.sub("", text)
    return text.replace("\r\r\n", "\n").replace("\r\n", "\n").replace("\r", "\n")


class TtySession:
    """One warm PDMS -tty process, driven with marker-delimited commands."""

    def __init__(self, cfg: Config, label: str = ""):
        self.cfg = cfg
        self.label = label or "default"
        self._lock = threading.RLock()
        self._proc: subprocess.Popen | None = None
        self._out_f = None
        self._log_path = ""
        self._log_offset = 0
        self._last_used = 0.0
        self._started_at = 0.0
        self._session_dir = ""
        self._closed = False
        atexit.register(self.stop)

    # ------------------------------------------------------------------ state
    @property
    def alive(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def state(self) -> dict:
        return {
            "backend": "tty",
            "label": self.label,
            "alive": self.alive,
            "pid": self._proc.pid if self._proc else None,
            "session_dir": self._session_dir,
            "log": self._log_path,
            "uptime_s": round(time.time() - self._started_at, 1) if self._started_at else 0,
            "idle_s": round(time.time() - self._last_used, 1) if self._last_used else 0,
            "project": self.cfg.project,
            "module": self.cfg.module,
            "mdb": self.cfg.mdb,
        }

    # ---------------------------------------------------------------- process
    def _build_command(self) -> str:
        cfg = self.cfg
        return 'cmd.exe /c "%s" %s %s %s %s -tty' % (
            str(cfg.pdms_bat), cfg.module, cfg.project, cfg.userpass, cfg.mdb)

    def _start(self) -> None:
        cfg = self.cfg
        problems = cfg.validate()
        if problems:
            raise TtyError("配置不完整：" + "；".join(problems))
        session_id = time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6]
        self._session_dir = str(Path(cfg.work_root, "sessions", session_id))
        Path(self._session_dir).mkdir(parents=True, exist_ok=True)
        self._log_path = str(Path(self._session_dir, "tty.log"))
        self._out_f = open(self._log_path, "wb")
        self._log_offset = 0
        cmdline = self._build_command()
        log.info("starting tty session: %s", cmdline)
        try:
            self._proc = subprocess.Popen(
                cmdline,
                cwd=cfg.pdms_dir,
                stdin=subprocess.PIPE,
                stdout=self._out_f,
                stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except Exception as exc:
            self._close_log()
            raise TtyError("启动 PDMS -tty 失败：%s" % exc) from exc
        self._started_at = time.time()
        self._last_used = self._started_at
        # handshake: the tty front end buffers stdin until the module is up
        token = "MCPREADY" + uuid.uuid4().hex[:10]
        try:
            self._send_lines(["$P " + token])
            self._wait_marker(token, cfg.start_timeout_s)
        except Exception:
            tail = self._tail(6000)
            self.stop()
            raise TtyError(
                "PDMS -tty 会话启动失败或超时。日志尾部：\n" + tail) from None
        log.info("tty session ready pid=%s dir=%s", self._proc.pid, self._session_dir)

    def ensure_started(self) -> None:
        with self._lock:
            if self.alive:
                if (self.cfg.idle_timeout_s > 0 and
                        time.time() - self._last_used > self.cfg.idle_timeout_s):
                    log.info("tty session idle for %ss, recycling", self.cfg.idle_timeout_s)
                    self.stop()
                else:
                    return
            if self._closed:
                raise TtyError("会话已关闭，不能再启动。")
            self._start()

    def stop(self) -> None:
        with self._lock:
            proc = self._proc
            self._proc = None
            if proc is not None:
                try:
                    if proc.poll() is None and proc.stdin:
                        try:
                            proc.stdin.close()
                        except Exception:
                            pass
                        try:
                            proc.wait(timeout=20)
                        except Exception:
                            subprocess.run(
                                ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                                capture_output=True,
                            )
                except Exception:
                    pass
            self._close_log()

    def _close_log(self) -> None:
        if self._out_f is not None:
            try:
                self._out_f.close()
            except Exception:
                pass
            self._out_f = None

    def close(self) -> None:
        self._closed = True
        self.stop()

    def finish(self, timeout: float = 30.0) -> dict:
        """Normal session exit: write the session file, then FINISH, and wait.

        This is the MCP-owned counterpart of the blocked raw 'FINISH' command:
        it writes the PDMS session file first (preserving the view/session
        state) and then ends the session process.
        """
        with self._lock:
            if not self.alive:
                return {"exited": True, "pid": None, "note": "session not running"}
            proc = self._proc
            pid = proc.pid
            try:
                self._send_lines(["call !!writeSessionFile()", "FINISH"])
            except Exception:
                pass
            exited = False
            try:
                proc.wait(timeout=timeout)
                exited = True
            except Exception:
                exited = False
            if exited:
                self._proc = None
                self._close_log()
            else:
                self.stop()
            return {"exited": exited, "pid": pid, "returncode": proc.poll()}

    # ------------------------------------------------------------------- I/O
    def _send_lines(self, lines: Iterable[str]) -> None:
        if not self.alive or self._proc.stdin is None:
            raise TtyError("PDMS -tty 会话未运行。")
        payload = "\r\n".join(lines) + "\r\n"
        try:
            self._proc.stdin.write(payload.encode("gbk", "replace"))
            self._proc.stdin.flush()
        except Exception as exc:
            raise TtyError("向 PDMS 会话写入失败：%s" % exc) from exc

    def _read_new(self) -> bytes:
        if not self._log_path or not os.path.exists(self._log_path):
            return b""
        with open(self._log_path, "rb") as fh:
            fh.seek(self._log_offset)
            data = fh.read()
        self._log_offset += len(data)
        return data

    def _tail(self, limit: int = 4000) -> str:
        try:
            data = Path(self._log_path).read_bytes()
        except Exception:
            return ""
        text = strip_control(data.decode("gbk", "replace"))
        return text[-limit:]

    def _wait_marker(self, marker: str, timeout: float,
                     max_bytes: int = 16 * 1024 * 1024) -> str:
        pattern = re.compile(r"(?m)^[ \t]*" + re.escape(marker) + r"[ \t]*$")
        buf = bytearray()
        deadline = time.time() + max(1, timeout)
        truncated = False
        while time.time() < deadline:
            chunk = self._read_new()
            if chunk:
                if len(buf) < max_bytes:
                    buf.extend(chunk)
                else:
                    truncated = True
                text = strip_control(buf.decode("gbk", "replace"))
                if pattern.search(text):
                    return text
            if self._proc is None or self._proc.poll() is not None:
                # drain and report
                buf.extend(self._read_new())
                text = strip_control(buf.decode("gbk", "replace"))
                if pattern.search(text):
                    return text
                raise TtyError(
                    "PDMS -tty 进程已退出（exit=%s）。日志尾部：\n%s"
                    % (self._proc.returncode if self._proc else "?", self._tail(4000)))
                time.sleep(0.05)
        raise TtyTimeout(
            "等待 PDMS 响应超时（%ss）。日志尾部：\n%s" % (timeout, self._tail(4000)))

    # -------------------------------------------------------------- execution
    def execute(self, commands: list[str], timeout: float | None = None,
                allow_write: bool | None = None,
                require_ok: bool = False) -> ExecResult:
        """Run PML statements in the warm session and return the log slice."""
        started = time.time()
        timeout = self.cfg.command_timeout_s if timeout is None else timeout
        allow_write = self.cfg.allow_write if allow_write is None else allow_write
        lines: list[str] = []
        for raw in commands:
            if raw is None:
                continue
            for line in str(raw).replace("\r\n", "\n").split("\n"):
                line = line.strip()
                if line:
                    lines.append(line)
        if not lines:
            raise TtyError("没有可执行的 PML 语句。")

        if not allow_write:
            blocked = [ln for ln in lines if _looks_like_write(ln)]
            if blocked:
                raise TtyError(
                    "只读模式拦截了可能修改数据的语句：" + "；".join(blocked[:5]) +
                    "。确需写入请传 allow_write=true。")
        for ln in lines:
            u = ln.strip().upper()
            if u in ("QUIT", "FINISH"):
                raise TtyError("QUIT/FINISH 由 MCP 会话管理器接管，不允许直接执行。")

        with self._lock:
            self.ensure_started()
            self._last_used = time.time()
            # drain anything left over so the slice starts clean
            self._read_new()
            marker = "MCP" + uuid.uuid4().hex[:12]
            begin, end = marker + "-B", marker + "-E"
            payload = ["$P " + begin] + lines + ["$P " + end]
            try:
                self._send_lines(payload)
                text = self._wait_marker(end, timeout)
            except TtyError:
                # one automatic restart for a dead session, then retry once
                if not self.alive:
                    log.warning("session died during command; restarting once")
                    self._start()
                    self._read_new()
                    marker = "MCP" + uuid.uuid4().hex[:12]
                    begin, end = marker + "-B", marker + "-E"
                    self._send_lines(["$P " + begin] + lines + ["$P " + end])
                    text = self._wait_marker(end, timeout)
                else:
                    raise
            finally:
                self._last_used = time.time()

        slice_text = _slice_between(text, begin, end)
        output_lines = []
        for line in slice_text.split("\n"):
            s = line.strip()
            if not s:
                continue
            if s == begin or s == end:
                continue
            if s.startswith("* "):
                # command echo; keep it out of the clean output
                continue
            output_lines.append(line.rstrip())
        output = "\n".join(output_lines).strip()
        errors = [ln.strip() for ln in output.split("\n") if _ERR_RE.search(ln)]
        ok = not errors
        if require_ok and not ok:
            ok = False
        if len(output) > self.cfg.max_output_chars:
            output = output[: self.cfg.max_output_chars] + "\n... [输出已截断]"
            truncated = True
        else:
            truncated = False
        return ExecResult(
            ok=ok,
            output=output,
            raw=slice_text,
            errors=errors,
            elapsed_ms=int((time.time() - started) * 1000),
            backend="tty",
            truncated=truncated,
        )

    def ping(self) -> bool:
        try:
            r = self.execute(["$P MCPPONG"], timeout=15, allow_write=True)
            return "MCPPONG" in r.output
        except Exception:
            return False


def _slice_between(text: str, begin: str, end: str) -> str:
    b = re.search(r"(?m)^[ \t]*" + re.escape(begin) + r"[ \t]*$", text)
    e = re.search(r"(?m)^[ \t]*" + re.escape(end) + r"[ \t]*$", text)
    if not b:
        return text
    start = b.end()
    stop = e.start() if e else len(text)
    return text[start:stop]
