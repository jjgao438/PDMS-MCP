# PDMS-MCP

一个用于 **AVEVA PDMS 12.1 SP4** 的 MCP（Model Context Protocol）服务器。
它让 AI 客户端（ZCode / Claude 等）真正驱动 PDMS：执行 PML、查询元素与成员、
求值表达式、运行宏、静态检查 PML、检索 AVEVA 二次开发知识库。

本机实测环境：PDMS 12.1 SP4.60（`D:\AVEVA\Plant\PDMS12.1.SP4`），Windows 10 x64，
Python 3.12。所有 PDMS 行为均在真实会话中验证过，文档中标注了实测结论。

---

## 1. 两种后端

| 后端 | 工作方式 | 是否需要改 PDMS 安装 | 适用场景 |
|---|---|---|---|
| **tty（默认）** | 启动一个**独立的无头** `pdms.bat ... -tty` 进程，保持常驻；命令走 stdin，输出走日志文件，用 `$P` 标记分界 | 不需要 | 查询、批量检查、生成/验证宏、不干扰已打开的 GUI 会话 |
| **live（可选）** | 在 PDMS 进程内加载 `PDMSMCPAddin.dll`，监听 `127.0.0.1:18765`，在**你当前打开的会话**里执行 PML；命令输出从 PDMS 命令窗的输出 EDIT 控件读取 | 需要复制 DLL 并登记 `DesignAddins.xml`，重启 PDMS | 需要操作当前 CE/当前会话、和人工操作共享上下文 |

`auto` 后端会优先用 live，没有 live 桥时自动回落到 tty。

> **重要边界**：tty 会话是**另一个 PDMS 会话**。它看到的是数据库的当前已提交状态；
> 你在 GUI 里未保存的修改它看不到，它的写入也要按 PDMS 多会话规则保存/刷新后才出现在 GUI。
> 需要"就在我眼前这个会话里执行"时，用 live 后端。

---

## 2. 快速开始

### 2.1 已注册到 ZCode

`%USERPROFILE%\.zcode\cli\config.json` 的 `mcp.servers.pdms` 已写入
（原配置备份为 `config.json.bak_pdmsmcp_<时间戳>`）。**重启 ZCode** 后左侧工具列表里会出现
`pdms` 服务器。

### 2.2 手动运行（调试用）

```bat
set PDMS_MCP_PDMS_DIR=D:\AVEVA\Plant\PDMS12.1.SP4
set PDMS_MCP_PROJECT=Sample
set PDMS_MCP_USERPASS=SAMPLE/SAMPLE
set PDMS_MCP_MDB=/SAMPLE
set PDMS_MCP_MODULE=Design
python -u -I C:\Tools\PDMS-MCP\server\pdms_mcp.py
```

服务器是 stdio JSON-RPC：stdout 只输出协议消息，日志在 stderr。

### 2.3 冒烟测试

```bat
python -I C:\Tools\PDMS-MCP\tests\mcp_client.py
python -I C:\Tools\PDMS-MCP\tests\mcp_tools_test.py
python -I C:\Tools\PDMS-MCP\tests\test_pml.py
```

`mcp_client.py` 会真的启动一个 PDMS `-tty` 会话并执行 `Q PROJECT` / `Q VAR !!CE`。

---

## 3. 工具一览

| 工具 | 作用 | 默认只读 |
|---|---|---|
| `pdms_status` | 配置、tty 会话状态、live 桥可用性、本机 PDMS 进程 | 是 |
| `pdms_start` | 启动/重启 tty 会话，可覆盖 project/userpass/mdb/module | — |
| `pdms_stop` | 停止 tty 会话，释放 license 与数据库会话 | — |
| `pdms_exec` | 执行一条或多条 PML 语句，返回控制台输出与错误行 | **是** |
| `pdms_eval` | 求值 PML 表达式（标量） | 是 |
| `pdms_element` | 读取元素类型/名称/宿主/指定属性 | 是 |
| `pdms_members` | 列出元素直接成员（类型 + 名称） | 是 |
| `pdms_run_macro` | 运行现有 `.mac` 或内联宏；先做静态检查 | **是** |
| `pml_lint` | 静态检查 PML 代码/宏（编码、Handle Any、MATCH、转义、块配对） | — |
| `pml_write_macro` | 写成 PDMS 可读的 **GBK + CRLF** 宏文件 | — |
| `pdms_knowledge` | 在 `knowledge/`（tty 实测问答/命令配方）+ aveva-dev references 中检索 | — |
| `pdms_projects` | 列出本机 PDMS 项目目录 | — |

### 3.1 典型调用

**查当前项目 / 当前元素**

```json
{"name":"pdms_exec","arguments":{"commands":["Q PROJECT","Q VAR !!CE"]}}
```

**读元素属性**

```json
{"name":"pdms_element","arguments":{
  "path":"/SAMPLE-ADMIN",
  "attributes":["DESC","PURP"]
}}
```

返回：

```json
{
  "found": true,
  "type": "SITE",
  "name": "/SAMPLE-ADMIN",
  "owner": "/*",
  "attributes": {"DESC": ""},
  "unsupported": ["XLEN"],
  "errors": ["(2,201) Element SITE /SAMPLE-ADMIN does not have attribute XLEN"]
}
```

**列成员**

```json
{"name":"pdms_members","arguments":{"path":"/*","limit":50}}
```

**求值**

```json
{"name":"pdms_eval","arguments":{"expression":"!!CE.NAME"}}
```

> PML 运算符两侧必须有空格：`1+2` 在本机实测会被静默解析成 `1`。
> `pdms_eval` 会直接拒绝这种写法，避免返回错值。

**运行只读宏（循环/条件必须走宏）**

```json
{"name":"pdms_run_macro","arguments":{
  "content":"$P LOOP-BEGIN\n!n = 0\ndo !m values !!CE.MEMBERS\n  !n = !n + 1\nenddo\n$P LOOP-DONE $!n"
}}
```

> PDMS 命令行不接受 `do ... enddo`（即使写成一行），循环/条件请用宏。
> `pdms_exec` 适合单条命令；`pdms_run_macro` 适合脚本。

**写入（显式开启）**

```json
{"name":"pdms_exec","arguments":{
  "commands":["NEW EQUI /MCPTEST"],
  "allow_write":true
}}
```

只读模式下，`NEW/DELETE/MODIFY/RENAME/MOVE/ATTRIBUTE/SET/SAVEWORK/$M...` 等会被拦截，
并返回明确提示。**这是启发式防护，不是数据库权限**；确需写入时请自己确认影响面。

### 3.2 返回结构

`pdms_exec` / `pdms_run_macro` 返回：

```json
{
  "ok": true,
  "output": "Name Sample Project\n...",
  "errors": [],
  "elapsed_ms": 804,
  "backend": "tty",
  "truncated": false
}
```

`errors` 是输出中所有含 `(模块,错误码)` 的行；PDMS 的 `^^` 是报错位置标记，不是乱码。

---

## 4. 配置

全部通过环境变量（`PDMS_MCP_` 前缀）：

| 变量 | 默认 | 说明 |
|---|---|---|
| `PDMS_MCP_PDMS_DIR` | 自动探测 `D:\AVEVA\Plant\PDMS12.1.SP4` | `pdms.bat` 所在目录 |
| `PDMS_MCP_MODULE` | `Design` | 启动模块（Design/Paragon/Admin/…） |
| `PDMS_MCP_PROJECT` | `Sample` | 项目名 |
| `PDMS_MCP_USERPASS` | `SAMPLE/SAMPLE` | 用户/密码 |
| `PDMS_MCP_MDB` | `/SAMPLE` | MDB，必须以 `/` 开头 |
| `PDMS_MCP_ALLOW_WRITE` | `0` | 默认是否允许写入 |
| `PDMS_MCP_START_TIMEOUT` | `240` | tty 启动超时秒数 |
| `PDMS_MCP_COMMAND_TIMEOUT` | `120` | 单条命令超时秒数 |
| `PDMS_MCP_IDLE_TIMEOUT` | `1800` | 会话空闲回收秒数 |
| `PDMS_MCP_MAX_OUTPUT_CHARS` | `200000` | 单次输出上限 |
| `PDMS_MCP_LIVE_HOST/PORT` | `127.0.0.1:18765` | live 桥地址 |
| `PDMS_MCP_LIVE_TOKEN` | 空 | live 桥可选 token |
| `PDMS_MCP_WORK` | `%TEMP%\pdms_mcp` | 会话日志、临时宏与结果文件 |
| `PDMS_MCP_KNOWLEDGE_DIR` | aveva-dev 插件 references | 知识库目录；可用 `;` 分隔多个；工作区 `knowledge/` 总是会被搜索 |
| `PDMS_MCP_LOG_LEVEL` | `INFO` | stderr 日志级别 |

---

## 5. 可选：安装 live 桥

```bat
cd /d C:\Tools\PDMS-MCP\addin
build.cmd                          :: 生成 PDMSMCPAddin.dll（.NET 3.5 x86）
python -I deploy.py                :: 只看计划，不改文件
python -I deploy.py --install      :: 备份 DesignAddins.xml + 复制 DLL + 登记
```

安装后**重启 PDMS**（或至少新开一个 Design 会话）才会加载。`deploy.py --start` 只新开一个
会话，不会关闭现有会话。卸载：

```bat
python -I deploy.py --remove       :: 移除登记；DLL 移到 _backup_pdmsmcp_<时间戳>\
```

live 桥的日志：`%TEMP%\pdms_mcp_addin.log`。如果 `Start()` 抛异常，PDMS 会静默不加载
addin，日志是唯一线索。

---

## 6. 实测结论与限制

**已实测（2026-11-17）**

- `pdms.bat Design Sample SAMPLE/SAMPLE /SAMPLE -tty` 可在 GUI 会话运行时并行启动；
  启动约 0.6–1 s，单条命令约 0.2–0.8 s。
- 命令走 stdin；关闭 stdin 会话退出（`PDMS_EXIT`，exit 0）。
- stdout 重定向到**文件**可靠；`RedirectStandardOutput` 抓不到 des 的输出。
- `$P` 标记、`Q ...` 输出、PDMS 错误文本都在日志里；控制标记
  `\x01PDMS_ECHO\x01` 等已自动剥离。
- `!e = $!p` 对不存在的路径会报 `(2,109)` 并中止宏；`OnError Continue` 可继续，
  但变量不会保留。因此元素查询先用 `Q NAME OF` 校验，再跑取数宏。
- `!e.MEMBERS.SIZE()` 与 `do !m values !e.MEMBERS` 可用；无名元素的 `NAME`
  返回 `=库/号` 形式。
- 属性不存在时 `!e.ATTR` 报 `(2,201)`；每个属性用独立变量，避免
  `(2,761) incompatible types`。
- 非图形会话里 **addin 不加载**（`Non Graphics Device (Appware will not be loaded)`）；
  MASTER 库只读，DESIGN 库可写。
- live 桥：`Command.Result` 对 `Q` 命令为空（四种 Run 变体都实测过），因此 addin
  在执行前后读取 PDMS 命令窗里**面积最大的可见 EDIT 控件**文本并取增量；
  `Q PROJECT` / `Q VAR !!CE` / `Q NAME OF ...` 均能拿到完整输出。
- live 桥里局部变量不跨 `Command` 调用保留，且 `$!var` 形式在 live 命令行不被接受；
  元素/成员查询因此改为**直接跑宏 + 结果文件**，不再依赖 `Q` 校验。

**已知限制**

1. tty 会话看不到 GUI 里未保存的修改；写入需要按 PDMS 多会话规则保存/刷新。
2. `pdms_members` 只列**直接**成员，不做递归。
3. 只读拦截是启发式：能挡住常见写命令，但不能替代数据库权限与人工判断。
4. live 桥需要改 PDMS 安装目录并重启；未安装时 `backend=live` 会明确报错。
5. 没有 3D 视图截图接口（PDMS 12.1 未提供把当前视图存图的命令/API）。
6. PML 运算符必须带空格；`MATCH()` 在本机恒为 0；`Handle Any` 块内赋值/`$P` 不保留。
   这些都已写进 `pml_lint` 与知识库提示。
7. 会话日志与临时宏保留在 `%TEMP%\pdms_mcp`，便于排查；不会自动删除用户数据。
8. live 输出捕获依赖"面积最大的可见 EDIT 控件"；如果当时打开了更大的文本框表单，
   可能抓错控件。需要确定的数据请用 `pdms_element` / `pdms_members` 的结构化结果。
9. live 桥与 tty 后端互不影响；`auto` 会优先 live，live 不可用时自动回落 tty。
10. 多个 PDMS 会话同时加载 addin 时，只有第一个能绑定 `18765`；后续会话的 addin 日志
    会记录绑定失败。需要多会话时，用 `PDMS_MCP_LIVE_PORT` 给不同会话指定端口
    （在 PDMS 启动环境里设置）。

---

## 7. 目录

```
C:\Tools\PDMS-MCP\
  server\
    pdms_mcp.py      MCP stdio 服务与工具实现
    tty_session.py   持久 -tty 会话（标记协议、编码、自愈、只读门）
    pml.py           PML 生成、结果解析、GBK 宏写入、静态 lint
    live_client.py   live 桥 TCP 客户端
    knowledge.py     知识库检索
    config.py        环境变量配置
  addin\
    PDMSMCPAddin.cs  live 桥（.NET 3.5 x86，IAddin + TCP + 模态错误看门狗）
    build.cmd        编译
    deploy.py        安装/卸载（默认 dry-run，先备份）
  tests\
    test_pml.py          纯函数单测（12 例）
    test_knowledge.py    多根知识库检索单测
    test_knowledge_corpus.py  清洗语料的静态+召回回归
    mcp_client.py        MCP 协议冒烟
    mcp_tools_test.py    真实 PDMS 工具测试
    mcp_readonly_loop_test.py  只读循环宏测试
  tools\
    register_mcp.py  ZCode 配置注册/移除（先备份）
  knowledge\          tty 实测命令问答与命令边界/配方（pdms_knowledge 检索）
  knowledge-aveva\    第三方 AVEVA/PDMS/E3D 参考文档（来源见第 10 节）
  install.py / install.bat  MCP 客户端注册脚本（自动备份配置）
  DEPLOY.md           目标机部署说明
  docs\ARCHITECTURE.md
```

---

## 8. 参考

- 知识库：`knowledge/`（本仓库实测语料）+ `knowledge-aveva/`（第三方开源文档，见第 10 节）；可用 `PDMS_MCP_KNOWLEDGE_DIR` 追加其他目录
- 官方源码：`D:\AVEVA\Plant\PDMS12.1.SP4\PMLLIB`、`PDMSUI`
- 既有实证：PDMS Copilot 项目的 tty-trainer 文档（TTY 通道、宏规则）
- AVEVA .NET API：`Aveva.Pdms.Utilities.CommandLine.Command`
  （`CreateCommand` / `RunInPdms` / `Result` / `Error` / `GetPMLVariableString`）

---

## 9. 实测命令知识库（2026-11-17 清洗）

`knowledge/` 是从 PDMS Copilot 本地知识库清洗出来的 **PDMS 12.1 SP4 命令/问答语料**，
由 `pdms_knowledge` 与 `knowledge-aveva/` 一起检索：

| 文件 | 内容 |
|---|---|
| `pdms-verified-qa.md` | 64 条 tty 实跑验证问答（175 行去重后 65 条，剔除 1 条 SYSCOM） |
| `pdms-command-limits.md` | PML1 能力边界、MATCH 边界、Handle Any 陷阱、tty 启动 |
| `pdms-command-recipes.md` | 批量改名/删除/新建/循环配方与常见错误 |
| `pdms-tty-measured-commands.md` | 本机 tty 实测命令表（查询/赋值/导航/定位/连接/不可用写法） |

清洗记录：`docs/knowledge-corpus.md`。验证：

```bat
python -I tests\test_knowledge.py
python -I tests\test_knowledge_corpus.py
```

注意：
- 路径/元素名均为示例，执行前替换；写操作需 `allow_write=true`。
- 知识库是关键词检索（中文二元分词 + 短语命中排序），**没有**复制 Copilot 的
  `embeddings.json`，也不依赖 Qwen3 向量模型。
- 新增知识文件需要重启 MCP/ZCode 才会被扫描；修改已有文件内容无需重启。


---

## 10. 第三方知识库与致谢

`knowledge-aveva/` 的 47 份 AVEVA PDMS/E3D 开发文档来自开源项目 **aveva-marine-dev-skill**：

- 开源仓库：https://github.com/erbi112211-boop/aveva-marine-dev-skill （MIT License）
- 来源推文：https://mp.weixin.qq.com/s/w4SxO7O3_-BDFEv8V65gkQ
  《AVEVAMarine二开资料太少，我用AI把官方安装目录翻了个底朝天（二开skill分享）》
- 公众号：AvevaMarine技术分享

版权归原作者所有，按 MIT 协议随本项目分发；详见 `knowledge-aveva/_SOURCE.md`。
