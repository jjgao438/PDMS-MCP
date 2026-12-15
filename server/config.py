# -*- coding: utf-8 -*-
"""Configuration for the PDMS MCP server.

All settings come from environment variables with the PDMS_MCP_ prefix so the
server can be registered in any MCP client without editing code.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ENV_PREFIX = "PDMS_MCP_"

_CANDIDATE_PDMS_DIRS = [
    r"D:\AVEVA\Plant\PDMS12.1.SP4",
    r"C:\AVEVA\Plant\PDMS12.1.SP4",
    r"D:\AVEVA\Marine\OH12.1.SP4",
    r"C:\AVEVA\Marine\OH12.1.SP4",
]

_CANDIDATE_PROJECT_DIRS = [
    r"D:\AVEVA\Plant\Projects12.1.SP4",
    r"C:\AVEVA\Plant\Projects12.1.SP4",
]


def _env(name: str, default: str = "") -> str:
    return os.environ.get(ENV_PREFIX + name, default)


def _env_int(name: str, default: int) -> int:
    raw = _env(name, "")
    try:
        return int(raw)
    except (TypeError, ValueError):
        return default


def _env_bool(name: str, default: bool) -> bool:
    raw = _env(name, "").strip().lower()
    if not raw:
        return default
    return raw in ("1", "true", "yes", "on", "y")


def _detect_pdms_dir() -> str:
    explicit = _env("PDMS_DIR", "").strip()
    if explicit:
        return explicit
    # PDMSEXE is set by evars.bat and may contain a trailing semicolon
    pdmsexe = os.environ.get("PDMSEXE", "").strip().rstrip(";").strip()
    if pdmsexe and Path(pdmsexe, "pdms.bat").is_file():
        return pdmsexe
    for cand in _CANDIDATE_PDMS_DIRS:
        if Path(cand, "pdms.bat").is_file():
            return cand
    return ""


def _default_work_root() -> str:
    explicit = _env("WORK", "").strip()
    if explicit:
        return explicit
    base = os.environ.get("TEMP") or os.environ.get("TMP") or str(Path.home())
    return str(Path(base) / "pdms_mcp")


def _default_knowledge_dir() -> str:
    explicit = _env("KNOWLEDGE_DIR", "").strip()
    if explicit:
        return explicit
    # The aveva-dev skill is installed under a versioned plugin cache directory.
    roots = [
        Path(os.environ.get("USERPROFILE", str(Path.home())), ".zcode", "cli",
             "plugins", "cache", "dev-ai-work-skills-plugins", "aveva-dev"),
    ]
    for root in roots:
        if not root.is_dir():
            continue
        candidates = sorted(root.glob("*/skills/aveva-dev/references"))
        if candidates:
            return str(candidates[-1])
    return ""


@dataclass
class Config:
    pdms_dir: str = field(default_factory=_detect_pdms_dir)
    module: str = field(default_factory=lambda: _env("MODULE", "Design"))
    project: str = field(default_factory=lambda: _env("PROJECT", "Sample"))
    userpass: str = field(default_factory=lambda: _env("USERPASS", "SAMPLE/SAMPLE"))
    mdb: str = field(default_factory=lambda: _env("MDB", "/SAMPLE"))
    work_root: str = field(default_factory=_default_work_root)
    knowledge_dir: str = field(default_factory=_default_knowledge_dir)
    allow_write: bool = field(default_factory=lambda: _env_bool("ALLOW_WRITE", False))
    start_timeout_s: int = field(default_factory=lambda: _env_int("START_TIMEOUT", 240))
    command_timeout_s: int = field(default_factory=lambda: _env_int("COMMAND_TIMEOUT", 120))
    idle_timeout_s: int = field(default_factory=lambda: _env_int("IDLE_TIMEOUT", 1800))
    max_output_chars: int = field(default_factory=lambda: _env_int("MAX_OUTPUT_CHARS", 200000))
    live_host: str = field(default_factory=lambda: _env("LIVE_HOST", "127.0.0.1"))
    live_port: int = field(default_factory=lambda: _env_int("LIVE_PORT", 18765))
    live_token: str = field(default_factory=lambda: _env("LIVE_TOKEN", ""))
    live_timeout_s: int = field(default_factory=lambda: _env_int("LIVE_TIMEOUT", 120))
    log_level: str = field(default_factory=lambda: _env("LOG_LEVEL", "INFO"))

    @property
    def pdms_bat(self) -> Path:
        return Path(self.pdms_dir, "pdms.bat")

    @property
    def knowledge_roots(self) -> list[str]:
        """Knowledge roots: the workspace corpus first, then the configured ones.

        PDMS_MCP_KNOWLEDGE_DIR accepts multiple directories separated by ';'
        (or '|').  The workspace `knowledge/` directory is always searched, so
        the curated PDMS command/QA corpus stays available without editing the
        global AVEVA skill cache.
        """
        roots: list[str] = []
        workspace = Path(__file__).resolve().parents[1]
        for sub in ("knowledge", "knowledge-aveva"):
            candidate = workspace / sub
            if candidate.is_dir():
                roots.append(str(candidate))
        explicit = _env("KNOWLEDGE_DIR", "").strip()
        if explicit:
            parts = [p.strip() for p in explicit.replace("|", ";").split(";") if p.strip()]
        elif self.knowledge_dir:
            parts = [self.knowledge_dir]
        else:
            parts = []
        roots.extend(parts)
        seen: set[str] = set()
        unique: list[str] = []
        for root in roots:
            key = os.path.normcase(os.path.abspath(root))
            if key in seen:
                continue
            seen.add(key)
            unique.append(root)
        return unique

    def validate(self) -> list[str]:
        problems = []
        if not self.pdms_dir:
            problems.append(
                "PDMS 安装目录未找到。请设置环境变量 PDMS_MCP_PDMS_DIR 指向 pdms.bat 所在目录。")
        elif not self.pdms_bat.is_file():
            problems.append("在 %s 下找不到 pdms.bat。" % self.pdms_dir)
        for name, value in (
            ("module", self.module),
            ("project", self.project),
            ("userpass", self.userpass),
            ("mdb", self.mdb),
        ):
            if not value or any(ch.isspace() for ch in value):
                problems.append("%s 含空白或为空(%r)，当前版本不支持带空格的取值。" % (name, value))
        if not self.mdb.startswith("/"):
            problems.append("MDB 必须以 / 开头，例如 /SAMPLE。")
        if "/" not in self.userpass:
            problems.append("USERPASS 必须是 用户/密码 形式，例如 SAMPLE/SAMPLE。")
        return problems

    def project_dirs(self) -> list[str]:
        explicit = _env("PROJECTS_DIR", "").strip()
        if explicit:
            return [explicit]
        return [p for p in _CANDIDATE_PROJECT_DIRS if Path(p).is_dir()]
