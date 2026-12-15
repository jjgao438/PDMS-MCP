# 把 PDMS 12.1 接进 AI：我开源了一个 PDMS MCP Server

> 备选标题（可选）
> - 不装插件、不抢界面：用 MCP 让 AI 真正驱动 PDMS
> - PDMS 二次开发的 AI 入口：PDMS-MCP 开源了

做 AVEVA PDMS 二次开发的人大概都有同感：AI 写代码越来越强，一到 PDMS 就"失明"。它不知道当前项目是什么、当前元件是谁、属性叫什么，也不知道这条命令 PDMS 认不认。结果就是 AI 只能写"看起来对"的 PML，靠人复制粘贴进命令窗，一条条试错。

我把自己在用的一个 MCP Server 开源了：**PDMS-MCP**。它让 ZCode、Claude 这类支持 MCP 的 AI 客户端连上 PDMS 12.1 SP4，能执行 PML、读取元素与成员、求值表达式、运行宏、静态检查 PML，也能检索本机的实测知识库。

## 它解决什么问题

日常用得最多的是这几类。

- **问当前项目和当前元件**：一句 `pdms_exec` 就能拿到 `Q PROJECT`、`Q VAR !!CE` 的结果；
- **查元素属性和子成员**：`pdms_element` / `pdms_members` 返回结构化 JSON，不用盯着滚动日志看；
- **判断一段宏能不能跑**：`pml_lint` 先做静态检查，再交给 `pdms_run_macro` 执行；
- **确认一条命令 PDMS 12.1 认不认**：`pdms_knowledge` 在实测语料里检索，不让 AI 猜。

项目有三个约束：不干扰已经打开的 PDMS 会话，默认只读，所有能力都要有本机实测依据。

## 架构：两种后端

```
MCP 客户端（ZCode / Claude）
        │  stdio: JSON-RPC 2.0
        ▼
  pdms_mcp.py  ── 15 个工具
        │
        ├── tty 后端（默认）
        │     └─ 独立无头 pdms.bat ... -tty
        │        命令走 stdin，输出走日志文件，$P 标记分界
        │
        └── live 后端（可选）
              └─ PDMSMCPAddin.dll（TCP 127.0.0.1:18765）
                 在你当前打开的 PDMS 会话里执行 PML
```

tty 后端默认启动一个独立的无头 `-tty` 进程，不改 PDMS 安装目录，也不抢界面。查询、批量检查、生成和验证宏都走这条路。实测启动大约 0.6 到 1 秒，一条命令 0.2 到 0.8 秒。

live 后端在 PDMS 进程内加载 `PDMSMCPAddin.dll`，命令通过本机 TCP 端口送进你当前打开的会话，适合需要操作当前 CE 的场景。`auto` 模式优先用 live，没有 live 桥就回落到 tty。

tty 是另一个 PDMS 会话，看不到 GUI 里未保存的修改；需要操作眼前这个会话，就用 live。

## 几个关键设计

### 默认只读

只读模式下，`NEW`、`DELETE`、`MODIFY`、`RENAME`、`MOVE`、`ATTRIBUTE`、`SET`、`SAVEWORK` 等写命令会被拦截，并返回明确提示。写入需要显式传 `allow_write=true`。这层防护是启发式的，不是数据库权限，但能避免 AI 顺手改模型。

### 结构化查询不靠屏幕文本

`pdms_element`、`pdms_members`、`pdms_eval` 不解析控制台回显。它们先生成 GBK + CRLF 的临时宏，用 `$M` 执行，宏把结果写进文件，再由 Python 读成 JSON。列宽、语言、回显都不会影响结果。

### 先 lint 再执行

`pml_lint` 覆盖了本机实测踩过的几类坑：非法转义（`\d` 这类）、`MATCH()` 恒为 0、`Handle Any` 块内赋值不保留、块配对、UTF-8 BOM 和 LF 等编码问题。

`pdms_run_macro` 会先跑 lint，有 error 级问题直接拒绝，`force=true` 可以绕过。

### 实测知识库

仓库自带 `knowledge/` 目录，里面的命令问答、能力边界、批量配方和实测命令表都是从本机 tty 实跑结果里清洗出来的，AI 通过 `pdms_knowledge` 检索。

`knowledge-aveva/` 收录了 47 份 AVEVA PDMS/E3D 开发参考文档，来自开源项目 **aveva-marine-dev-skill**：

- 开源仓库：https://github.com/erbi112211-boop/aveva-marine-dev-skill （MIT License）
- 来源推文：https://mp.weixin.qq.com/s/w4SxO7O3_-BDFEv8V65gkQ
  《AVEVAMarine二开资料太少，我用AI把官方安装目录翻了个底朝天（二开skill分享）》
- 公众号：AvevaMarine技术分享

这批文档版权归原作者所有，按 MIT 协议随本项目分发，详见 `knowledge-aveva/_SOURCE.md`。

## 15 个工具

| 类别 | 工具 |
|---|---|
| 会话管理 | `pdms_status`、`pdms_start`、`pdms_stop`、`pdms_exit`、`pdms_esc` |
| 执行与读取 | `pdms_exec`、`pdms_eval`、`pdms_element`、`pdms_members`、`pdms_query` |
| 宏与检查 | `pdms_run_macro`、`pml_lint`、`pml_write_macro` |
| 知识库与项目 | `pdms_knowledge`、`pdms_projects` |

## 快速开始

下面以 ZCode 客户端为例，其他支持 MCP 的客户端可以参考 `mcp-config.example.json`。

环境要求：Windows x64、Python 3.9 以上（推荐 3.12）、AVEVA PDMS 12.1 SP4，以及可用的 license。服务器只用 Python 标准库，不需要安装第三方包。

```bat
REM 克隆仓库后，注册到 ZCode（会自动备份原 config.json）
REM 把下面的路径换成你机器上 pdms.bat 所在的目录（盘符和路径以实际安装为准）
install.bat --pdms-dir "你的PDMS安装目录\PDMS12.1.SP4" ^
  --project Sample --userpass SAMPLE/SAMPLE --mdb /SAMPLE
```

重启 ZCode，工具列表里会出现 `pdms` 服务器。冒烟测试用这条命令。

```bat
python -I tests\mcp_client.py
```

调用示例。

```json
{"name":"pdms_exec","arguments":{
  "commands":["Q PROJECT","Q VAR !!CE"]
}}
```

返回结果。

```json
{
  "ok": true,
  "output": "Name Sample Project\n...",
  "errors": [],
  "elapsed_ms": 104,
  "backend": "tty",
  "truncated": false
}
```

不装 live 桥也能用；需要操作当前 GUI 会话时再装 `addin`。安装前建议先 dry-run 看计划，`--install` 会备份 `DesignAddins.xml`，卸载时 DLL 会被移动到备份目录，不会删除。

## 实测与边界

在 PDMS 12.1 SP4（Windows 10 x64、Python 3.12）上做过验证，结果如下：

- PML 纯函数单测 12 例、知识库单测 7 例通过；
- MCP 协议冒烟：15 个工具正常列出；
- live 和 tty 双后端真实执行 `Q PROJECT`、元素/成员查询、表达式求值；
- 安装脚本在临时配置上试写，保留已有条目并生成备份。

几个已知限制，README 里有完整清单。

1. tty 会话看不到 GUI 未保存的修改；
2. `pdms_members` 只列直接成员，不递归；
3. 只读门是启发式的，不能替代数据库权限与人工判断；
4. live 输出捕获依赖"面积最大的可见 EDIT 控件"，需要确定数据请用结构化查询；
5. 没有 3D 视图截图接口；
6. 本机实测环境是 PDMS 12.1 SP4，其他版本或 E3D 需要自行验证。

## 项目结构

```
PDMS-MCP/
  server/            MCP 服务、tty 会话、PML 生成与解析、live 客户端、知识库检索
  addin/             可选 live 桥（.NET 3.5 x86）+ 编译/部署脚本
  knowledge/         实测命令问答、边界、配方
  knowledge-aveva/   第三方 AVEVA PDMS/E3D 参考文档（来源见上）
  tests/             单测与冒烟测试
  tools/             注册脚本与实验工具
  docs/              架构文档、部署说明
  install.py / install.bat / mcp-config.example.json
```

## 开源地址

**GitHub：**https://github.com/luckhu0204/PDMS-MCP

欢迎 Star、Issue、PR。目前想补的方向有这么几块。

- 补充更多本机实测过的结构化查询；
- 其他 PDMS 版本或 E3D 的适配验证；
- 知识库语料和避坑记录。

接下来想做的是 PDMS 内的步进式建模，让每一步执行后都能在视图里看到建模过程。

如果你也在用 AI 做 PDMS 二次开发，欢迎在评论区聊聊遇到的坑。

欢迎关注公众号「三维建模AI开发笔记」，后续会继续更新 PDMS 与 AI 结合的实践。

---

*文中的示例账号 `SAMPLE/SAMPLE` 是 PDMS Sample 项目默认账号，请按自己的项目修改。*
