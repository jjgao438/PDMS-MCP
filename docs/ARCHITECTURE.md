# PDMS-MCP 架构

## 1. 目标

把 PDMS 12.1 SP4 变成一个可被 AI 客户端调用的工具面：执行 PML、读取模型数据、
校验宏、检索二次开发知识。核心约束：

- **不干扰用户已打开的 PDMS 会话**（默认）；
- **默认只读**，写入必须显式开启；
- 所有 PDMS 交互都基于本机实测过的通道，不靠猜测 API。

## 2. 总体数据流

```
MCP client (ZCode/Claude)
        │  stdio: newline-delimited JSON-RPC 2.0
        ▼
server/pdms_mcp.py  ── tools/call 分发
        │
        ├── Backend("tty")  ──► server/tty_session.py
        │                         │  stdin:  $P <id>-B / commands / $P <id>-E
        │                         │  stdout: <session>/tty.log (file redirection)
        │                         ▼
        │                     pdms.bat Design <project> <user>/<pass> /<MDB> -tty
        │
        └── Backend("live") ──► server/live_client.py
                                  │  TCP 127.0.0.1:18765, one JSON line
                                  ▼
                              PDMSMCPAddin.dll (inside the user's PDMS)
                                  │  Command.CreateCommand(...).RunInPdms()
                                  ▼
                              current GUI session
```

## 3. 为什么默认用 tty

PDMS 12.1 没有公开的远程命令接口。可选通道只有三条：

1. **进程内 addin**：最稳，但必须改安装目录并重启 PDMS；
2. **GUI 命令窗注入（Win32）**：不改安装，但依赖焦点/DPI/窗口句柄，脆弱；
3. **`-tty` 无头会话**：不改安装、不抢 UI、错误是文本、可脚本化。

已有实证（PDMS Copilot 项目的 tty-trainer 文档）表明第 3 条稳定可用，
因此作为默认后端。addin 作为可选后端保留，用于"必须操作当前会话"的场景。

## 4. tty 会话协议

### 4.1 启动

```
cmd.exe /c "<PDMS>\pdms.bat" <module> <project> <user>/<pass> /<MDB> -tty
```

- 模块名必须是**第一个**参数（项目在前会启动 mon，des 报
  `Unable to open communications file`）；
- stdin 是管道，stdout/stderr 重定向到 `<work>/sessions/<id>/tty.log`；
- 启动后用 `$P <token>` 握手，等到该行出现才算就绪。

### 4.2 单次命令

```
$P MCPxxxx-B
<一行或多行 PML>
$P MCPxxxx-E
```

- `_wait_marker` 从上次读取偏移开始 tail 日志，等待**独立成行**的结束标记；
- 命令回显行以 `* ` 开头，与 `$P` 输出区分；
- 控制标记 `\x01PDMS_ECHO\x01`、`\x01PDMS_NOECHO\x01`、
  `\x01PDMS_SHOWCONSOLE\x01` 统一剥离；
- 输出中所有含 `(模块,错误码)` 的行进入 `errors`。

### 4.3 结构化查询

`pdms_element` / `pdms_members` / `pdms_eval` 不解析控制台文本，而是：

1. 生成一个 GBK + CRLF 宏；
2. `$M <宏>` 执行；
3. 宏用 `object FILE(...)` + `Open('WRITE')` + `WriteRecord(...)` 写结果文件
   （UTF-8 with BOM）；
4. Python 读文件、去 BOM、解析 `KEY=VALUE`。

这样输出不受控制台回显、列宽、语言影响。

### 4.4 元素解析的两步法

`!e = $!p` 对不存在的路径会报 `(2,109)` 并中断宏；`OnError Continue` 虽能继续，
但赋值不会发生，`!e.unset()` 本身也会报 `(2,751)`。因此：

1. 先执行 `!mcpP = '<path>'` + `Q NAME OF $!mcpP`；
2. 出现 `(2,109)` 或没有 `Name ...` 行 → 判定不存在；
3. 否则再跑取数宏。

### 4.5 类型安全

PML 变量带类型，同一变量先后接 STRING 和 REAL 会报
`(2,761) Cannot assign variable to result - incompatible types`。
生成器为每个属性分配独立变量（`!v100`、`!v101`…），成员循环里固定用
`!m`/`!v2`/`!v3`。

## 5. 只读门

`_looks_like_write()` 是启发式白名单：

- 明确只读：`Q/QUERY/SHOW/LIST/$P`；
- 控制流：`do/enddo/if/else/endif/handle/endhandle/skip/return/...`；
- `!` 赋值：允许，但检测 `.DELETE(`、`.CREATE(`、`.MODIFY(`、`.SET(` 等变更方法；
- 其他一律视为写，需要 `allow_write=true`。

`pdms_run_macro` 额外做两件事：

1. 先 `pml_lint`，有 error 级问题直接拒绝（`force=true` 可绕过）；
2. 逐行判断宏是否只读；只读宏不需要 `allow_write`，含写语句的宏需要。

这不是数据库权限，不能替代人工影响面判断。

## 6. 静态检查规则（pml_lint）

来自知识库与本机实测：

| 规则 | 级别 | 依据 |
|---|---|---|
| 反斜杠后接字母（`\d` 等） | error | `\d` 会让解析器放弃整行 |
| `MATCH()` | warning | 本机实测恒为 0 |
| `Handle Any` 块内赋值/`$P` | warning | 块内效果不保留、不输出 |
| `do/if/define/handle` 不配对 | error | 宏结构 |
| `then ... endif` 同行 | warning | 宏里应一条语句一行 |
| UTF-8 BOM / UTF-8 无 BOM / LF | warning | PDMS 按 ANSI(GBK) 读 |
| `DELETE WORLD` / `KILL` | warning | 破坏性语句 |

## 7. live 桥

### 7.1 线程模型

- `Start()` 在 PDMS UI 线程执行，捕获 `SynchronizationContext` 并创建隐藏
  `Control`（强制句柄）；
- 后台线程 `AcceptLoop` 接收 TCP；
- 每个请求在线程池里处理，执行 PML 时 `SynchronizationContext.Send` /
  `Control.Invoke` 回到 UI 线程；
- `ModalError` 看门狗每 2 秒查找并点击 PDMS 的模态 Error 对话框——失败命令弹框会
  堵死命令队列，看门狗必须在**另一个线程**上工作。

### 7.2 协议

一行一个 JSON：

```json
{"op":"exec","command":"Q PROJECT","allow_write":false,"mode":"pdms"}
{"op":"ping"}
{"op":"status"}
```

`mode` 可选 `pdms`（默认，RunInPdms）、`run`（Run）、`current`
（RunInCurrentScope）、`currentpdms`（RunInCurrentScopeInPdms）。

响应：

```json
{"ok":true,"output":"...","error":"","elapsed_ms":12}
```

### 7.2.1 命令输出捕获

实测：`Command.Result` 对 `Q` 命令在四种 Run 变体下都为空。PDMS 命令窗的输出在
一个可见的 `WindowsForms10.EDIT` 控件里（输入行是另一个小 EDIT）。addin 在命令
前后各读一次**面积最大的可见 EDIT** 文本，取增量作为 `output`：

- `after` 以 `before` 开头 → 新文本 = `after[before.length:]`；
- 否则（缓冲区滚动/截断）→ 取 `after` 尾部最多 8000 字符。

这样 `Q PROJECT`、`Q VAR !!CE`、`Q NAME OF /SAMPLE-ADMIN` 都能拿到完整输出。
限制：如果当时打开了面积更大的文本框表单，可能选错控件。

### 7.2.2 live 里的变量与元素查询

- 局部变量不跨 `Command` 调用保留；`$!var` 形式在 live 命令行不被接受。
- 因此 `pdms_element` / `pdms_members` 在 live 模式跳过 `Q` 校验，直接跑
  "宏 + 结果文件"；结果文件为空即视为元素不存在。
- 可选 token 从 `PDMSMCPAddin.token`（DLL 同目录）或 `PDMS_MCP_LIVE_TOKEN` 读取。

### 7.3 部署

`addin/deploy.py` 默认 dry-run；`--install` 时：

1. 备份 `DesignAddins.xml` 为 `*.bak_pdmsmcp_<时间戳>`；
2. 在 `</ArrayOfString>` 前插入 `<string>PDMSMCPAddin</string>`；
3. 复制 DLL 到 PDMS 目录。

`--remove` 移除登记，并把 DLL **移动**到 `_backup_pdmsmcp_<时间戳>\`，不删除。

## 8. 故障模式

| 症状 | 原因 | 处理 |
|---|---|---|
| 启动超时 | 项目/用户/MDB 错、license 不足、PDMS 正在升级 | 看 `<session>\tty.log` 尾部 |
| 命令超时 | 长循环、模态框、数据库锁 | 提高 timeout；live 模式看门狗会点 OK |
| 会话中途死亡 | PDMS 崩溃/被踢 | `execute` 自动重启一次并重试 |
| `pdms_element` found=false | 路径不存在或 MDB 不对 | 先 `Q NAME OF $!p` 确认 |
| 属性在 `unsupported` | 该元素类型没有这个属性 | 查元素类型属性权威表 |
| live 不可用 | addin 未安装/未重启/端口占用 | 看 `%TEMP%\pdms_mcp_addin.log` |

## 9. 扩展点

- 新工具：在 `pdms_mcp.py` 用 `@tool(...)` 注册，返回 dict；`tools/call` 自动分发。
- 新结构化查询：在 `pml.py` 加 `build_*_macro` + `parse_*_result`，沿用
  "宏写结果文件 → Python 解析"的模式。
- 新后端：实现 `Backend.exec/state` 两个方法即可接入 `choose_backend`。
- 新 lint 规则：在 `pml.lint_pml` 里追加，保持 `error` 只用于确定会失败/损坏的写法。
