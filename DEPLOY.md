# PDMS-MCP 便携包 — 目标机部署说明

这个包是 PDMS-MCP 的**自包含导出**：源码、知识库、测试、live 桥 addin
和一份 aveva-dev 参考知识库副本。除了 Python 标准库和本机已安装的 PDMS 12.1 SP4，
**不需要任何 pip 包、数据库文件或原工作区路径**。

导出日期：2026-12-14

---

## 1. 包内容

| 路径 | 作用 | 是否必需 |
|---|---|---|
| `server\` | MCP stdio 服务（纯标准库）：`pdms_mcp.py`、`tty_session.py`、`pml.py`、`live_client.py`、`knowledge.py`、`config.py`、`csaai*.py` | **必需** |
| `knowledge\` | 本机实测的 PML 命令/问答/配方语料（10 个 md），`pdms_knowledge` 自动检索 | **必需** |
| `knowledge-aveva\` | aveva-dev 插件 references 副本（47 文件），避免目标机没装该插件时知识库缩水 | 可选 |
| `addin\` | live 桥：`PDMSMCPAddin.cs` 源码、已编译 `PDMSMCPAddin.dll`、`build.cmd`、`deploy.py` | 可选（不用 live 后端可忽略） |
| `tests\` | 纯函数单测 + MCP 协议冒烟 + 真实 PDMS 工具测试 | 建议保留 |
| `tools\` | 项目工具脚本（含 `register_mcp.py`、`build_csaai_catalog.py`；部分旧脚本依赖 Pillow，与 MCP 运行无关） | 可选 |
| `docs\` | 架构与知识库清洗记录 | 可选 |
| `install.py` / `install.bat` | 目标机一键注册到 ZCode 的 `config.json` | **必需** |
| `mcp-config.example.json` | 给 Claude Desktop 等标准 MCP 客户端的配置样例 | 可选 |
| `README.md` | 原项目说明（工具一览、环境变量、限制） | 参考 |
| `MANIFEST.sha256` | 全部文件的 SHA-256，便于传输后核对完整性 | 参考 |

> 原工作区根目录的 `*.png`、`*.txt` 探针文件、`%D%` 空目录是调试残留，**没有**打包；
> 它们仍在原工作区，未被删除或修改。

---

## 2. 前置条件

1. Windows x64（本机实测 Windows 10 19045）。
2. **Python 3.9 或更高**，推荐 3.12（本机实测 3.12.10）。安装时勾选 “Add python.exe to PATH”。
3. AVEVA PDMS **12.1 SP4**，记录好：
   - PDMS 安装目录（含 `pdms.bat`，本机为 `D:\AVEVA\Plant\PDMS12.1.SP4`）；
   - 项目名、用户/密码、MDB（本机为 `Sample`、`SAMPLE/SAMPLE`、`/SAMPLE`）；
   - 目标机上有可用 license。
4. 包解压到**本机固定目录**（例如 `D:\Tools\pdms-mcp-portable-20261214`）。
   建议路径不含空格与中文，减少旧工具兼容问题；MCP 本身支持空格路径。

---

## 3. 安装到 ZCode（推荐）

在解压目录打开 `cmd`：

```bat
install.bat --pdms-dir "D:\AVEVA\Plant\PDMS12.1.SP4" --project Sample --userpass SAMPLE/SAMPLE --mdb /SAMPLE
```

它会：

1. 检查 `server\pdms_mcp.py` 与 `pdms.bat` 是否存在；
2. 把现有 `%USERPROFILE%\.zcode\cli\config.json` 备份为
   `config.json.bak_pdmsmcp_<时间戳>`；
3. 只写入 `mcp.servers.pdms` 一个条目（命令 = 当前 Python，参数 = `-u -I <包>\server\pdms_mcp.py`，
   env 里带 PDMS 目录/项目/用户/MDB/模块和包内 `knowledge-aveva`）；
4. 打印最终条目。

只预览、不改文件：

```bat
install.bat --print-only
```

**重启 ZCode** 后，工具列表里会出现 `pdms` 服务器（`pdms_status`、`pdms_exec` 等 15 个工具）。

参数说明：

| 参数 | 默认 | 说明 |
|---|---|---|
| `--pdms-dir` | 自动探测 D/C 盘的 PDMS12.1.SP4、OH12.1.SP4 | `pdms.bat` 所在目录 |
| `--project` | `Sample` | PDMS 项目名 |
| `--userpass` | `SAMPLE/SAMPLE` | 用户/密码，必须含 `/` |
| `--mdb` | `/SAMPLE` | 必须以 `/` 开头 |
| `--module` | `Design` | Design / Paragon / Admin 等 |
| `--python` | 当前解释器 | 目标机 Python 绝对路径 |
| `--config` | `%USERPROFILE%\.zcode\cli\config.json` | 其他 ZCode 配置位置 |
| `--knowledge-dir` | 包内 `knowledge-aveva` | 额外知识库；可用 `;` 分隔多个 |
| `--generic` | — | 打印标准 `mcpServers` JSON，不改配置 |
| `--remove` | — | 备份后移除 `pdms` 条目 |

---

## 4. 安装到其他 MCP 客户端（Claude Desktop 等）

```bat
install.bat --generic > pdms-mcp-servers.json
```

把输出里的 `mcpServers.pdms` 合并进客户端的 MCP 配置；或直接参考
`mcp-config.example.json` 改路径。注意：

- `command` 必须是目标机的 Python 绝对路径；
- `args` 里的 `server\pdms_mcp.py` 必须是本包解压后的绝对路径；
- `env` 里的 PDMS 目录/项目/用户/MDB 必须改成目标机的值。

---

## 5. 验证（按顺序）

### 5.1 纯函数自检（不启动 PDMS，几秒）

```bat
python -I tests\test_pml.py
python -I tests\test_knowledge.py
python -I tests\test_knowledge_corpus.py
```

预期全部 `OK`。这些测试覆盖 PML lint、GBK 宏写入、结果解析、知识库检索。

### 5.2 MCP 协议 + 真实 PDMS 冒烟

```bat
python -I tests\mcp_client.py
```

它会启动一个**独立的无头 `-tty` PDMS 会话**（不干扰已打开的 GUI），依次执行
`initialize`、`tools/list`、`pdms_status`、`pml_lint`、`Q PROJECT`、`Q VAR !!CE`，
然后关闭 stdin 让会话退出。预期看到 15 个工具名和 `Name Sample Project` 之类输出。

若失败：看 `pdms_status` 返回的配置问题、`%TEMP%\pdms_mcp\sessions\<id>\tty.log` 尾部，
以及 `python -I -c "import sys; print(sys.version)"` 是否是 64 位 Python。

---

## 6. 可选：安装 live 桥（在你当前打开的 PDMS 会话里执行）

只有需要“操作当前 CE / 当前会话”时才需要。默认的 tty 后端不需要改 PDMS 安装目录。

1. 复制 DLL 并登记（**先 dry-run 看计划**）：

```bat
cd /d <包目录>\addin
python -I deploy.py --pdms-dir "D:\AVEVA\Plant\PDMS12.1.SP4"
python -I deploy.py --pdms-dir "D:\AVEVA\Plant\PDMS12.1.SP4" --install
```

`--install` 会先备份 `DesignAddins.xml`，再把 `PDMSMCPAddin.dll` 复制到 PDMS 目录并登记；
**不删除任何文件**。

2. **重启 PDMS**（或至少新开一个 Design 会话）加载 addin。日志：
   `%TEMP%\pdms_mcp_addin.log`。

3. 验证：让 MCP 用 live 后端，`pdms_status` 的 `live_available` 应为 `true`；
   `pdms_exec` 返回 `backend: "live"`。

### DLL 兼容性

- 导出的 `PDMSMCPAddin.dll` 是针对 **PDMS 12.1 SP4、.NET 3.5 x86** 编译的。
  目标机 PDMS 是**同版本**时可直接复用。
- 若目标机 PDMS 补丁版本不同、或换成 E3D/Marine，请用目标机 PDMS 目录里的
  `Aveva.*.dll` 重新编译：

```bat
cd /d <包目录>\addin
build.cmd "D:\AVEVA\Plant\PDMS12.1.SP4"
```

`build.cmd` 使用 `C:\Windows\Microsoft.NET\Framework\v3.5\csc.exe`（Windows 自带，
需在“启用或关闭 Windows 功能”里勾选 .NET Framework 3.5）。

卸载 live 桥（DLL 会**移动**到 `_backup_pdmsmcp_<时间戳>`，不删除）：

```bat
python -I deploy.py --pdms-dir "D:\AVEVA\Plant\PDMS12.1.SP4" --remove
```

---

## 7. 目标机差异点清单（部署时逐项确认）

| 项 | 本机值（示例） | 目标机要做什么 |
|---|---|---|
| PDMS 安装目录 | `D:\AVEVA\Plant\PDMS12.1.SP4` | `--pdms-dir` |
| 项目 / 用户 / 密码 / MDB | `Sample` / `SAMPLE/SAMPLE` / `/SAMPLE` | `--project --userpass --mdb` |
| Python | `C:\Path\To\Python312\python.exe` | `--python` 或让 `install.bat` 用 PATH 里的 python |
| 包目录 | `<解压目录>\pdms-mcp-portable-20261214` | 解压到目标机任意固定目录 |
| 知识库 | 包内 `knowledge` + `knowledge-aveva` | 默认已配好；如目标机装了更新的 aveva-dev，可用 `--knowledge-dir` 指过去 |
| live 端口 | `127.0.0.1:18765` | 多会话并装 addin 时用 `PDMS_MCP_LIVE_PORT` 区分 |

---

## 8. 常用环境变量（详见 `README.md` 第 4 节）

| 变量 | 默认 | 说明 |
|---|---|---|
| `PDMS_MCP_PDMS_DIR` | 自动探测 | `pdms.bat` 目录 |
| `PDMS_MCP_PROJECT` / `_USERPASS` / `_MDB` / `_MODULE` | `Sample` / `SAMPLE/SAMPLE` / `/SAMPLE` / `Design` | 会话参数 |
| `PDMS_MCP_ALLOW_WRITE` | `0` | 默认拒绝写命令 |
| `PDMS_MCP_KNOWLEDGE_DIR` | 空 | 额外知识库，`;` 分隔 |
| `PDMS_MCP_WORK` | `%TEMP%\pdms_mcp` | 会话日志/临时宏 |
| `PDMS_MCP_START_TIMEOUT` / `_COMMAND_TIMEOUT` | `240` / `120` | 超时秒数 |
| `PDMS_MCP_LIVE_HOST` / `_PORT` / `_TOKEN` | `127.0.0.1` / `18765` / 空 | live 桥 |

---

## 9. 故障排查

| 症状 | 处理 |
|---|---|
| ZCode 里没有 `pdms` 工具 | 确认已重启；检查 `config.json` 的 `mcp.servers.pdms`；看 ZCode 的 MCP 日志 |
| `PDMS 安装目录未找到` | 用 `--pdms-dir` 重跑，或设置 `PDMS_MCP_PDMS_DIR` |
| tty 启动超时 | 检查项目/用户/MDB/license；看 `%TEMP%\pdms_mcp\sessions\*\tty.log` |
| `(2,109)` / 元素不存在 | 路径或 MDB 不对；先 `pdms_exec ["Q NAME OF <path>"]` |
| live 不可用 | addin 未装/未重启/端口占用；看 `%TEMP%\pdms_mcp_addin.log` |
| 中文输出乱码 | 包内 md/py/json 均为 UTF-8；控制台请用 `chcp 65001` 或看 `pdms_exec` 的 JSON 返回 |
| 知识库检索不到 | 确认 `knowledge\` 与 `knowledge-aveva\` 在包内；新增文件需重启 MCP |

---

## 10. 安全说明

- 默认只读：写命令需要显式 `allow_write=true`，这是启发式门，不是数据库权限。
- tty 会话是**另一个** PDMS 会话：看不到 GUI 里未保存的修改。
- 安装/卸载脚本只新增或移除自己的条目；修改 `config.json` 前先备份；
  live 桥卸载是**移动** DLL，不删除。
- 本包不含用户密码以外的新凭据；`SAMPLE/SAMPLE` 是原项目示例账号，按目标机实际账号修改。
