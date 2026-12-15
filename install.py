# -*- coding: utf-8 -*-
"""Register the portable PDMS-MCP server in a local MCP client.

Typical use on a new machine (run from the unpacked folder):

    python install.py --pdms-dir "D:\\AVEVA\\Plant\\PDMS12.1.SP4" \
        --project Sample --userpass SAMPLE/SAMPLE --mdb /SAMPLE

    python install.py --print-only          # show the entry, change nothing
    python install.py --generic             # print mcpServers JSON for any client
    python install.py --remove              # remove the entry (config is backed up)

Behaviour:
  * only the "pdms" entry inside mcp.servers is added, updated or removed;
  * the existing config.json is copied to config.json.bak_pdmsmcp_<stamp> first;
  * nothing is ever deleted (only that one JSON key is replaced/removed).

No third-party packages are required.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SERVER = HERE / "server" / "pdms_mcp.py"
DEFAULT_CONFIG = Path(os.environ.get("USERPROFILE", str(Path.home()))) / ".zcode" / "cli" / "config.json"

CANDIDATE_PDMS_DIRS = [
    r"D:\AVEVA\Plant\PDMS12.1.SP4",
    r"C:\AVEVA\Plant\PDMS12.1.SP4",
    r"D:\AVEVA\Marine\OH12.1.SP4",
    r"C:\AVEVA\Marine\OH12.1.SP4",
]


def log(text: str = "") -> None:
    try:
        print(text)
    except UnicodeEncodeError:  # very old console code page
        print(text.encode("gbk", "replace").decode("gbk", "replace"))


def detect_pdms_dir() -> str:
    pdmsexe = os.environ.get("PDMSEXE", "").strip().rstrip(";").strip()
    if pdmsexe and Path(pdmsexe, "pdms.bat").is_file():
        return pdmsexe
    for candidate in CANDIDATE_PDMS_DIRS:
        if Path(candidate, "pdms.bat").is_file():
            return candidate
    return ""


def build_entry(args: argparse.Namespace) -> dict:
    python = str(Path(args.python).resolve()) if args.python else sys.executable
    env = {
        "PDMS_MCP_PDMS_DIR": args.pdms_dir,
        "PDMS_MCP_PROJECT": args.project,
        "PDMS_MCP_USERPASS": args.userpass,
        "PDMS_MCP_MDB": args.mdb,
        "PDMS_MCP_MODULE": args.module,
        "PDMS_MCP_LOG_LEVEL": args.log_level,
    }
    if args.knowledge_dir:
        env["PDMS_MCP_KNOWLEDGE_DIR"] = args.knowledge_dir
    return {
        "command": python,
        "args": ["-u", "-I", str(SERVER)],
        "env": env,
    }


def load_config(path: Path) -> dict:
    if not path.is_file():
        return {}
    text = path.read_text(encoding="utf-8-sig")
    if not text.strip():
        return {}
    data = json.loads(text)
    if not isinstance(data, dict):
        raise SystemExit("config.json 顶层不是 JSON 对象，已停止（未修改任何文件）: %s" % path)
    return data


def backup(path: Path) -> Path:
    stamp = time.strftime("%Y%m%d_%H%M%S")
    dst = path.with_name(path.name + ".bak_pdmsmcp_" + stamp)
    shutil.copy2(path, dst)
    return dst


def save_config(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp_pdmsmcp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def main() -> int:
    ap = argparse.ArgumentParser(description="Register PDMS-MCP in a local MCP client config.")
    ap.add_argument("--config", default=str(DEFAULT_CONFIG),
                    help="ZCode config.json 路径（默认 %%USERPROFILE%%\\.zcode\\cli\\config.json）")
    ap.add_argument("--name", default="pdms", help="MCP 服务器名（默认 pdms）")
    ap.add_argument("--pdms-dir", default="", help="pdms.bat 所在目录；省略则自动探测")
    ap.add_argument("--project", default="Sample")
    ap.add_argument("--userpass", default="SAMPLE/SAMPLE")
    ap.add_argument("--mdb", default="/SAMPLE")
    ap.add_argument("--module", default="Design")
    ap.add_argument("--log-level", default="INFO")
    ap.add_argument("--python", default="", help="目标机 Python 解释器路径；默认当前解释器")
    ap.add_argument("--knowledge-dir", default="",
                    help="额外知识库目录；默认使用包内 knowledge-aveva（存在时）")
    ap.add_argument("--no-knowledge-aveva", action="store_true",
                    help="不把包内 knowledge-aveva 写入配置")
    ap.add_argument("--print-only", action="store_true", help="只打印条目，不写文件")
    ap.add_argument("--generic", action="store_true",
                    help="以标准 mcpServers 结构打印（Claude Desktop 等客户端）")
    ap.add_argument("--remove", action="store_true", help="从配置中移除该条目（先备份）")
    ap.add_argument("--skip-check", action="store_true", help="跳过 pdms.bat 存在性检查")
    args = ap.parse_args()

    if not SERVER.is_file():
        log("ERROR: 找不到 %s（包不完整？）" % SERVER)
        return 1

    if not args.pdms_dir:
        args.pdms_dir = detect_pdms_dir()
    if not args.pdms_dir:
        log("ERROR: 未找到 PDMS 安装目录，请加 --pdms-dir 指向 pdms.bat 所在目录。")
        return 1
    if not args.skip_check and not Path(args.pdms_dir, "pdms.bat").is_file():
        log("ERROR: %s 下找不到 pdms.bat，请检查 --pdms-dir。" % args.pdms_dir)
        return 1

    if not args.knowledge_dir and not args.no_knowledge_aveva:
        bundled = HERE / "knowledge-aveva"
        if bundled.is_dir():
            args.knowledge_dir = str(bundled)

    entry = build_entry(args)

    if args.generic:
        log(json.dumps({"mcpServers": {args.name: entry}}, ensure_ascii=False, indent=2))
        return 0

    config_path = Path(args.config)
    data = load_config(config_path)
    servers = data.setdefault("mcp", {}).setdefault("servers", {})
    if not isinstance(servers, dict):
        log("ERROR: 配置里的 mcp.servers 不是对象，已停止（未修改任何文件）。")
        return 1

    if args.remove:
        if args.name not in servers:
            log("配置里没有 %s 条目，无需移除。" % args.name)
            return 0
        if config_path.is_file():
            bak = backup(config_path)
            log("已备份: %s" % bak)
        del servers[args.name]
        save_config(config_path, data)
        log("已从 %s 移除 %s。" % (config_path, args.name))
        return 0

    if args.print_only:
        log(json.dumps({args.name: entry}, ensure_ascii=False, indent=2))
        return 0

    if config_path.is_file():
        bak = backup(config_path)
        log("已备份: %s" % bak)
    servers[args.name] = entry
    save_config(config_path, data)
    log("已写入 %s" % config_path)
    log(json.dumps({args.name: entry}, ensure_ascii=False, indent=2))
    log("")
    log("下一步：重启 ZCode（或重新加载 MCP 客户端），然后运行: python -I tests\\mcp_client.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
