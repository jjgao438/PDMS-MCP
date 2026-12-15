# -*- coding: utf-8 -*-
"""PML code generation, result parsing, macro writing and static lint.

The generation patterns below are taken from measured behaviour on this
machine (PDMS 12.1 SP4) and from official PMLLIB sources:

  * `$P <text>` prints to the tty log; `$!var` expands a variable.
  * `!e = $!p` resolves a DBREF from a string and ABORTS on an unknown name;
    `OnError Continue` keeps the macro alive but leaves the variable unset.
  * `!e.MEMBERS.SIZE()` and `do !m values !e.MEMBERS` are the measured
    member-list idioms (probe 2026-11-17).
  * FILE: `object FILE(path)` + `Open('WRITE')` + `WriteRecord(text)` writes
    UTF-8 with a BOM; `Close()`.
  * Reusing one variable for values of different PML types raises
    (2,761) incompatible types, so every attribute gets its own !vN.
"""
from __future__ import annotations

import io
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

# --------------------------------------------------------------------- basics


def pml_path(path: str) -> str:
    """PML accepts forward slashes; Windows backslashes are converted."""
    return str(path).replace("\\", "/")


def pml_quote(value: str, what: str = "字符串") -> str:
    """Return a safe PML single-quoted literal.

    PML string escapes are fragile (a backslash before a letter is a known
    parser killer), so anything that needs escaping is rejected instead of
    guessed at.
    """
    s = str(value)
    if "\n" in s or "\r" in s:
        raise ValueError("%s不能包含换行。" % what)
    if "'" in s or '"' in s:
        raise ValueError("%s不能包含单引号或双引号：%r" % (what, s))
    if "\\" in s:
        raise ValueError("%s不能包含反斜杠（PML 转义不可靠）：%r" % (what, s))
    return "'" + s + "'"


@dataclass
class LintIssue:
    severity: str  # error | warning | info
    line: int
    message: str

    def as_dict(self) -> dict:
        return {"severity": self.severity, "line": self.line, "message": self.message}


# ------------------------------------------------------------------- linting

_KEYWORD_PAIRS = [
    (r"^\s*do\b", r"^\s*enddo\b", "do / enddo"),
    (r"^\s*if\b", r"^\s*endif\b", "if / endif"),
    (r"^\s*define\s+method\b", r"^\s*endmethod\b", "define method / endmethod"),
    (r"^\s*define\s+function\b", r"^\s*endfunction\b", "define function / endfunction"),
    (r"^\s*handle\b", r"^\s*endhandle\b", "handle / endhandle"),
]

_BAD_ESCAPE = re.compile(r"(?<!\\)\\([A-Za-z])")


def lint_pml(text: str, filename: str | None = None,
             check_encoding: bool = True) -> list[LintIssue]:
    """Static checks distilled from the AVEVA knowledge base + local experience."""
    issues: list[LintIssue] = []
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")

    # ---- encoding / line endings (file mode only)
    if filename and check_encoding:
        try:
            raw = Path(filename).read_bytes()
        except Exception:
            raw = b""
        if raw:
            if raw.startswith(b"\xef\xbb\xbf"):
                issues.append(LintIssue(
                    "error", 1,
                    "文件带 UTF-8 BOM；PDMS 按 ANSI(GBK) 读取，BOM 会破坏首行。请存为 GBK 无 BOM。"))
            else:
                try:
                    raw.decode("ascii")
                except UnicodeDecodeError:
                    try:
                        raw.decode("utf-8")
                        if any(b > 127 for b in raw):
                            issues.append(LintIssue(
                                "warning", 1,
                                "文件看起来是 UTF-8；PDMS 的 PML 文件应按 GBK 保存，"
                                "否则中文会变乱码。"))
                    except UnicodeDecodeError:
                        pass
            if b"\n" in raw and b"\r\n" not in raw:
                issues.append(LintIssue(
                    "warning", 1, "行尾是 LF；PDMS 宏惯例为 CRLF。"))

    # ---- line-by-line checks
    handle_depth = 0
    for idx, raw_line in enumerate(lines, 1):
        line = raw_line.rstrip()
        stripped = line.strip()
        low = stripped.lower()

        # illegal PML string escapes (\d, \n, ...).  \\ is the only sane escape.
        for m in _BAD_ESCAPE.finditer(line):
            issues.append(LintIssue(
                "error", idx,
                "疑似非法转义 \\%s；PML 字符串里反斜杠后接字母会让解析器放弃整行。"
                "路径请用正斜杠，或写成 \\\\。" % m.group(1)))

        # MATCH() is measured broken on this machine
        if re.search(r"\bmatch\s*\(", low):
            issues.append(LintIssue(
                "warning", idx,
                "本机实测 MATCH() 恒返回 0（如 match('/SAMPLE-ADMIN','/*') 与 "
                "match(...,'*ADMIN*') 都为 0），条件会永假。改用 SUBSTRING/REPLACE 等。"))

        if low.startswith("handle"):
            handle_depth += 1
        if low.startswith("endhandle"):
            handle_depth = max(0, handle_depth - 1)
        if handle_depth > 0:
            if re.search(r"^\s*!{1,2}[A-Za-z_][A-Za-z0-9_]*\s*=", line):
                issues.append(LintIssue(
                    "warning", idx,
                    "Handle Any 块内的变量赋值不会保留到块外（本机实测）。"))
            if re.search(r"\$P\b", line):
                issues.append(LintIssue(
                    "warning", idx,
                    "Handle Any 块内的 $P 不会输出（本机实测）。"))

        # obviously destructive statements
        u = stripped.upper()
        if u.startswith("DELETE WORLD") or u.startswith("KILL "):
            issues.append(LintIssue(
                "warning", idx, "破坏性语句：%s。请确认这是有意为之。" % stripped[:40]))

        # semicolon: PML1 does not use statement terminators (HML does)
        if ";" in line and not low.startswith("--"):
            issues.append(LintIssue(
                "info", idx, "PML1 语句通常不用分号结尾；若这是 HML 语句可忽略。"))

    # ---- block balance
    for open_re, close_re, label in _KEYWORD_PAIRS:
        opens = sum(1 for l in lines if re.search(open_re, l, re.I))
        closes = sum(1 for l in lines if re.search(close_re, l, re.I))
        if opens != closes:
            issues.append(LintIssue(
                "error", 1, "%s 不配对：%d 个开始 / %d 个结束。" % (label, opens, closes)))

    # ---- one statement per line: a "then ... endif" pair on one line is a
    #      known failure shape for macros, not for the command line
    for idx, line in enumerate(lines, 1):
        if re.search(r"\bthen\b.*\bendif\b", line, re.I):
            issues.append(LintIssue(
                "warning", idx,
                "then 与 endif 写在同一行；宏里建议一条语句一行。"))

    return issues


def has_errors(issues: list[LintIssue]) -> bool:
    return any(i.severity == "error" for i in issues)


# ---------------------------------------------------------------- macro files


def write_macro_file(path: str, lines: list[str], lint: bool = True,
                     force: bool = False) -> list[LintIssue]:
    """Write a GBK + CRLF macro (PDMS reads ANSI).  Returns lint issues."""
    text = "\r\n".join(lines) + "\r\n"
    issues = lint_pml(text) if lint else []
    if lint and has_errors(issues) and not force:
        raise ValueError(
            "宏未通过静态检查：" + "；".join(
                "第%d行 %s" % (i.line, i.message) for i in issues if i.severity == "error"))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    data = text.encode("gbk", "replace")
    Path(path).write_bytes(data)
    return issues


# ------------------------------------------------------------- result readers


def read_result_file(path: str) -> dict | None:
    """Read a PML WriteRecord result file (UTF-8 with BOM, GBK fallback)."""
    p = Path(path)
    if not p.is_file():
        return None
    raw = p.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    text = None
    for enc in ("utf-8", "gbk"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        text = raw.decode("gbk", "replace")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    out = {"_lines": text.split("\n"), "_raw": text}
    for line in out["_lines"]:
        if not line or "=" not in line:
            continue
        key, _, val = line.partition("=")
        out.setdefault(key.strip(), []).append(val)
    return out


def _first_value(data: dict | None, key: str) -> str | None:
    """First `key=value` line from a result file, independent of dict shape."""
    if not data:
        return None
    prefix = key + "="
    for line in data.get("_lines", []):
        if line.startswith(prefix):
            return line[len(prefix):]
    vals = data.get(key)
    return vals[0] if vals else None


def parse_element_result(data: dict | None) -> dict:
    if not data:
        return {"found": False, "attributes": {}, "unsupported": []}
    attrs: dict[str, str] = {}
    unsupported: list[str] = []
    lines = data.get("_lines", [])
    current = None
    for line in lines:
        if line.startswith("ATTR "):
            current = line[5:].strip()
            attrs.setdefault(current, None)
        elif line.startswith("VAL=") and current:
            attrs[current] = line[4:]
            current = None
    for k, v in list(attrs.items()):
        if v is None:
            unsupported.append(k)
            del attrs[k]
    return {
        "found": bool(_first_value(data, "TYPE")),
        "type": _first_value(data, "TYPE"),
        "name": _first_value(data, "NAME"),
        "owner": _first_value(data, "OWNER"),
        "attributes": attrs,
        "unsupported": unsupported,
    }


def parse_members_result(data: dict | None) -> dict:
    if not data:
        return {"found": False, "count": 0, "members": []}
    members = []
    cur = {}
    for line in data.get("_lines", []):
        if line == "MEMBER":
            cur = {}
        elif line.startswith("MTYPE="):
            cur["type"] = line[6:]
        elif line.startswith("MNAME="):
            cur["name"] = line[6:]
            if cur:
                members.append(cur)
                cur = {}
    count_raw = _first_value(data, "COUNT") or "0"
    try:
        count = int(float(count_raw))
    except ValueError:
        count = len(members)
    return {
        "found": bool(_first_value(data, "TYPE")),
        "type": _first_value(data, "TYPE"),
        "name": _first_value(data, "NAME"),
        "count": count,
        "members": members,
    }


# ---------------------------------------------------------------- generators


def _header(marker: str) -> list[str]:
    return ["OnError Continue", "$P %s-B" % marker]


def _footer(marker: str) -> list[str]:
    return ["$P %s-E" % marker]


_MEMBER_IDX_RE = re.compile(r"^(?P<base>.+?)\.(?i:members)\[(?P<idx>\d+)\]\s*$")


def build_element_macro(path: str, result_path: str, marker: str,
                        attributes: list[str] | None = None) -> list[str]:
    """Element reader.  `path` may address a member directly with a
    `.members[N]` suffix (e.g. `/PIPE1/BRAN1.members[3]`), which resolves via
    two steps because PML name literals cannot carry method chains."""
    m = _MEMBER_IDX_RE.match(path.strip())
    base, member_idx = (m.group("base"), int(m.group("idx"))) if m else (path, None)
    p = pml_quote(pml_path(base), "元素路径")
    r = pml_quote(pml_path(result_path), "结果文件路径")
    lines = _header(marker) + [
        "!p = " + p,
        "!e = $!p",
    ]
    if member_idx is not None:
        lines.append("!e = !e.MEMBERS[%d]" % member_idx)
    lines += [
        "!f = object FILE(" + r + ")",
        "!f.open('WRITE')",
        "!v0 = !e.TYPE",
        "!f.writeRecord('TYPE=' & !v0)",
        "!v1 = !e.NAME",
        "!f.writeRecord('NAME=' & !v1)",
        "!o = '<<unset>>'",
        "!o = !e.OWNER.NAME",
        "!f.writeRecord('OWNER=' & !o)",
    ]
    for i, attr in enumerate(attributes or []):
        a = re.sub(r"[^A-Za-z0-9_]", "", attr)
        if not a:
            continue
        # one variable per attribute: reusing !v across PML types triggers
        # (2,761) Cannot assign variable to result - incompatible types
        lines += [
            "!f.writeRecord('ATTR %s')" % a,
            "!v%s = !e.%s" % (100 + i, a),
            "!f.writeRecord('VAL=' & !v%s)" % (100 + i),
        ]
    lines += ["!f.close()"] + _footer(marker)
    return lines


def build_members_macro(path: str, result_path: str, marker: str) -> list[str]:
    m = _MEMBER_IDX_RE.match(path.strip())
    base, member_idx = (m.group("base"), int(m.group("idx"))) if m else (path, None)
    p = pml_quote(pml_path(base), "元素路径")
    r = pml_quote(pml_path(result_path), "结果文件路径")
    lines = _header(marker) + [
        "!p = " + p,
        "!e = $!p",
    ]
    if member_idx is not None:
        lines.append("!e = !e.MEMBERS[%d]" % member_idx)
    lines += [
        "!f = object FILE(" + r + ")",
        "!f.open('WRITE')",
        "!v0 = !e.TYPE",
        "!f.writeRecord('TYPE=' & !v0)",
        "!v1 = !e.NAME",
        "!f.writeRecord('NAME=' & !v1)",
        "!n = 0",
        "!n = !e.MEMBERS.SIZE()",
        "!f.writeRecord('COUNT=' & !n)",
        "do !m values !e.MEMBERS",
        "  !f.writeRecord('MEMBER')",
        "  !v2 = !m.TYPE",
        "  !f.writeRecord('MTYPE=' & !v2)",
        "  !v3 = !m.NAME",
        "  !f.writeRecord('MNAME=' & !v3)",
        "enddo",
        "!f.close()",
    ] + _footer(marker)
    return lines


def build_eval_macro(expression: str, result_path: str, marker: str) -> list[str]:
    r = pml_quote(pml_path(result_path), "结果文件路径")
    expr = expression.strip()
    if not expr or "\n" in expr or "\r" in expr:
        raise ValueError("表达式为空或包含换行。")
    lines = _header(marker) + [
        "!f = object FILE(" + r + ")",
        "!f.open('WRITE')",
        "!v = (" + expr + ")",
        "!f.writeRecord('VAL=' & !v)",
        "!f.close()",
    ] + _footer(marker)
    return lines


_ATTR_SAFE = re.compile(r"[^A-Za-z0-9_]")


def build_query_macro(path: str, indices: list[int], attrs: list[str],
                      result_path: str, marker: str) -> list[str]:
    """Structured attribute query over an element and/or its members.

    `indices` empty -> query the element itself; otherwise each index selects
    `!e.MEMBERS[n]`.  Every (member, attr) pair gets its own !v variable
    (reusing one variable across PML types triggers (2,761)), and an
    `ATTR <name>` marker line precedes each value so a missing `VAL=` line
    identifies an unsupported attribute (OnError Continue skips it).
    """
    p = pml_quote(pml_path(path), "元素路径")
    r = pml_quote(pml_path(result_path), "结果文件路径")
    clean = [a for a in (_ATTR_SAFE.sub("", a or "") for a in (attrs or [])) if a]
    if not clean:
        raise ValueError("attrs 为空或全部非法。")
    lines = _header(marker) + [
        "!p = " + p,
        "!e = $!p",
        "!f = object FILE(" + r + ")",
        "!f.open('WRITE')",
        "!v0 = !e.TYPE",
        "!f.writeRecord('TYPE=' & !v0)",
        "!v1 = !e.NAME",
        "!f.writeRecord('NAME=' & !v1)",
    ]
    if not indices:
        indices = [0]
        at_element = True
    else:
        at_element = False
    for n in indices:
        lines.append("!f.writeRecord('MEMBER')")
        lines.append("!f.writeRecord('IDX=%d')" % n)
        if at_element:
            lines.append("!m%d = !e" % n)
        else:
            lines.append("!m%d = !e.MEMBERS[%d]" % (n, n))
        for i, a in enumerate(clean):
            # PML variable names cannot contain underscores (measured:
            # `!t1_2 = 'B'` aborts the sequence), so index math keeps the
            # generated names alphanumeric and collision-free (i < 1000).
            v = "w%04d%03d" % (n, i)
            lines += [
                "!f.writeRecord('ATTR %s')" % a,
                "!%s = !m%d.%s" % (v, n, a),
                "!f.writeRecord('VAL=' & !%s)" % v,
            ]
    lines += ["!f.close()"] + _footer(marker)
    return lines


def parse_query_result(data: dict | None) -> dict:
    """Parse build_query_macro output into structured rows.

    An `ATTR <name>` marker followed by no `VAL=` line means the attribute is
    unsupported on that element (OnError Continue skipped the assignment).
    """
    if not data:
        return {"found": False, "rows": []}
    rows: list[dict] = []
    cur: dict | None = None
    pending: str | None = None

    def flush_pending():
        nonlocal pending
        if cur is not None and pending:
            cur["unsupported"].append(pending)
        pending = None

    for line in data.get("_lines", []):
        if line == "MEMBER":
            flush_pending()
            cur = {"index": 0, "attrs": {}, "unsupported": []}
            rows.append(cur)
            continue
        if line.startswith("IDX=") and cur is not None:
            flush_pending()
            try:
                cur["index"] = int(float(line[4:]))
            except ValueError:
                cur["index"] = line[4:]
            continue
        if line.startswith("ATTR "):
            flush_pending()
            pending = line[5:].strip()
            if cur is not None:
                cur["attrs"][pending] = None   # placeholder until VAL arrives
            continue
        if line.startswith("VAL=") and cur is not None and pending:
            cur["attrs"][pending] = line[4:]
            pending = None
            continue
        if line.startswith("TYPE="):
            if rows and "type" not in rows[-1]:
                rows[-1]["type"] = line[5:]
            continue
        if line.startswith("NAME="):
            if rows and "name" not in rows[-1]:
                rows[-1]["name"] = line[5:]
    flush_pending()
    # drop placeholder attrs that never got a value (recorded as unsupported)
    for cur in rows:
        cur["attrs"] = {k: v for k, v in cur.get("attrs", {}).items()
                        if v is not None}
    return {
        "found": bool(_first_value(data, "TYPE")),
        "type": _first_value(data, "TYPE"),
        "name": _first_value(data, "NAME"),
        "rows": rows,
    }



# ------------------------------------------------------------- query helpers

_ERR_CODE_RE = re.compile(r"\((\d+),(\d+)\)\s*(.*)")


def extract_errors(output: str) -> list[dict]:
    """Structured PDMS error extraction from console output.

    Returns one dict per line carrying a `(module,code)` PDMS error code:
    {"code": "7,3", "module": "7", "line_no": "3", "text": "<whole line>"}.
    """
    out: list[dict] = []
    for ln in (output or "").split("\n"):
        s = ln.strip()
        m = _ERR_CODE_RE.search(s)
        if not m:
            continue
        out.append({
            "code": "%s,%s" % (m.group(1), m.group(2)),
            "module": m.group(1),
            "line_no": m.group(2),
            "text": s[:300],
        })
    return out


_NAME_RE = re.compile(r"^\s*Name\s+(.+?)\s*$", re.I)


def parse_q_name(output: str) -> str | None:
    """Extract the element name from `Q NAME OF $!p` output."""
    for line in output.split("\n"):
        m = _NAME_RE.match(line)
        if m:
            return m.group(1)
    return None
