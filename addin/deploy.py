# -*- coding: utf-8 -*-
"""Deploy the optional PDMS MCP live-bridge addin.

Dry-run by default: prints exactly what would change.
  python deploy.py                 # show plan
  python deploy.py --install       # copy DLL + register in DesignAddins.xml
  python deploy.py --install --start --project Sample --userpass SAMPLE/SAMPLE --mdb /SAMPLE
  python deploy.py --remove        # unregister and move the DLL to a backup folder

Safety rules (from the user's standing instructions):
  * the original DesignAddins.xml is copied to a timestamped .bak first;
  * nothing is deleted: --remove moves the DLL into a backup folder;
  * an already-running PDMS is never killed; --start only launches a new one.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
DLL = HERE / "PDMSMCPAddin.dll"
ENTRY = "PDMSMCPAddin"
DEFAULT_PDMS = r"D:\AVEVA\Plant\PDMS12.1.SP4"


def _xml_path(pdms: Path) -> Path:
    return pdms / "DesignAddins.xml"


def _backup(path: Path) -> Path:
    stamp = time.strftime("%Y%m%d_%H%M%S")
    dst = path.with_name(path.name + ".bak_pdmsmcp_" + stamp)
    shutil.copy2(path, dst)
    return dst


def plan(pdms: Path) -> list[str]:
    steps = []
    xml = _xml_path(pdms)
    if not DLL.is_file():
        steps.append("缺少 %s（先运行 addin/build.cmd）" % DLL)
        return steps
    if not xml.is_file():
        steps.append("缺少 %s" % xml)
        return steps
    text = xml.read_text(encoding="utf-8-sig", errors="replace")
    if ENTRY in text:
        steps.append("DesignAddins.xml 已包含 %s（只覆盖 DLL）" % ENTRY)
    else:
        steps.append("备份 %s" % xml)
        steps.append("在 %s 中插入 <string>%s</string>" % (xml, ENTRY))
    steps.append("复制 %s -> %s" % (DLL, pdms / DLL.name))
    return steps


def install(pdms: Path) -> int:
    xml = _xml_path(pdms)
    if not DLL.is_file():
        print("ERROR: 找不到 %s，先运行 addin\\build.cmd" % DLL)
        return 1
    if not xml.is_file():
        print("ERROR: 找不到 %s" % xml)
        return 1
    text = xml.read_text(encoding="utf-8-sig", errors="replace")
    if ENTRY not in text:
        bak = _backup(xml)
        print("已备份: %s" % bak)
        marker = "</ArrayOfString>"
        if marker not in text:
            print("ERROR: DesignAddins.xml 结构不符合预期（找不到 </ArrayOfString>）")
            return 1
        text = text.replace(marker, "  <string>%s</string>\r\n%s" % (ENTRY, marker), 1)
        xml.write_text(text, encoding="utf-8-sig", newline="")
        print("已注册: %s" % ENTRY)
    else:
        print("DesignAddins.xml 已有 %s，跳过注册" % ENTRY)
    dst = pdms / DLL.name
    shutil.copy2(DLL, dst)
    print("已复制: %s" % dst)
    return 0


def remove(pdms: Path) -> int:
    xml = _xml_path(pdms)
    if xml.is_file():
        text = xml.read_text(encoding="utf-8-sig", errors="replace")
        if "<string>%s</string>" % ENTRY in text:
            bak = _backup(xml)
            print("已备份: %s" % bak)
            text = text.replace("  <string>%s</string>\r\n" % ENTRY, "")
            text = text.replace("<string>%s</string>" % ENTRY, "")
            xml.write_text(text, encoding="utf-8-sig", newline="")
            print("已移除注册: %s" % ENTRY)
    dll = pdms / DLL.name
    if dll.is_file():
        bakdir = pdms / ("_backup_pdmsmcp_" + time.strftime("%Y%m%d_%H%M%S"))
        bakdir.mkdir(parents=True, exist_ok=True)
        shutil.move(str(dll), str(bakdir / DLL.name))
        print("已移动 DLL 到: %s" % (bakdir / DLL.name))
    return 0


def start(pdms: Path, module: str, project: str, userpass: str, mdb: str) -> int:
    bat = pdms / "pdms.bat"
    if not bat.is_file():
        print("ERROR: 找不到 %s" % bat)
        return 1
    cmd = 'cmd.exe /c "%s" %s %s %s %s' % (bat, module, project, userpass, mdb)
    print("启动: %s" % cmd)
    subprocess.Popen(cmd, cwd=str(pdms),
                     creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdms-dir", default=DEFAULT_PDMS)
    ap.add_argument("--install", action="store_true")
    ap.add_argument("--remove", action="store_true")
    ap.add_argument("--start", action="store_true")
    ap.add_argument("--module", default="Design")
    ap.add_argument("--project", default="Sample")
    ap.add_argument("--userpass", default="SAMPLE/SAMPLE")
    ap.add_argument("--mdb", default="/SAMPLE")
    args = ap.parse_args()
    pdms = Path(args.pdms_dir)
    if args.remove:
        return remove(pdms)
    if args.install:
        rc = install(pdms)
        if rc == 0 and args.start:
            return start(pdms, args.module, args.project, args.userpass, args.mdb)
        return rc
    if args.start:
        return start(pdms, args.module, args.project, args.userpass, args.mdb)
    print("== 计划（未改动任何文件；加 --install 执行）==")
    for s in plan(pdms):
        print("  -", s)
    print("提示: 安装后需要重启 PDMS 才会加载 addin；--start 只会新开一个会话，不会关闭现有会话。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
