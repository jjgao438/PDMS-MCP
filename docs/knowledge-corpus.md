# PDMS-MCP 实测知识库（清洗记录）

`knowledge/` 目录是 2026-11-17 从 `PDMS Copilot` 的本地知识库中清洗出来的
**PDMS 12.1 SP4 命令/问答语料**，供 `server/knowledge.py` 的 `pdms_knowledge` 工具使用。

## 文件

| 文件 | 内容 |
|---|---|
| `pdms-verified-qa.md` | 64 条 tty 实跑验证问答（去重后保留；原库另有 6 条 `selfqa` 问答已剔除，其中 `k498` 使用错误的循环关键字和带通配的 match） |
| `pdms-command-limits.md` | 命令行/PML1 能力边界、MATCH 边界、Handle Any 陷阱、tty 启动方式 |
| `pdms-command-recipes.md` | 批量改名/删除/新建/循环等可执行配方与常见错误写法 |
| `pdms-tty-measured-commands.md` | 本机 tty 实测命令表：查询、赋值、导航、定位、连接、实测不可用写法 |

## 来源与清洗

- 源数据：`D:\AVEVA\Plant\PDMS12.1.SP4\PDCopilot\knowledge.json`
- 原库：501 条（315 doc / 181 qa / 5 correction）；`ttyverified` 问答 175 行，按问题去重后 **65 条**。
- `knowledge/` 保留 **64 条**：剔除 `k817`（`SYSCOM` 可执行任意 OS 命令，不适合放入 MCP 语料）。
- 剔除：`pdms-admin-commands`（198 块管理员/数据库重配置手册，与建模/PML 相关性低）、
  `selfqa` 6 条（其中 `k498` 有 `!values`、`match(*...)` 等错误；其余为会话叙事/重复）、
  标题/半句垃圾块（如 `k1484`、`k1487`）。
- 修正：
  - `PART('/PIPE45/B9',2,'/')` → 第 2 段实际是 `PIPE45`；`B9` 是第 3 段；
  - `MATCH` 精确边界：无通配子串可用（返回位置），带 `*` 恒 0；
  - `do/enddo` 必须走宏（`pdms_run_macro`），`pdms_exec` 逐行送入不认；
  - `SAVE` 不是命令行命令，保存用 `SAVEWORK`；
  - 方向回读看 `Q MEM` 表头（`Members`/`Mback`），不要拿成员循环顺序当判据；
  - 去掉 Copilot 专属的“沙箱”“自动读 `!var`”“`!!pdcResult`”描述，改成 PDMS-MCP 的
    `allow_write` / `pdms_eval` / `$P $!var` / 结果文件口径。

## 使用注意

- 所有路径/元素名（`/100-B-1`、`/PIPES`、`/W2-P1`、`/PDC-*` 等）都是**示例**，执行前替换。
- 标为“写操作”的配方必须显式 `allow_write=true`；标为“高风险/破坏性”的先只读确认范围。
- `pdms_exec` 只适合单行命令；循环/判断用 `pdms_run_macro` 写成 GBK 宏执行。
- `!var` 不会自动回传：单值用 `pdms_eval`；宏内回读用 `$P $!var`（tty）或结果文件。
- 知识库是关键词检索（中文二元分词 + 短语命中排序），不是向量检索；
  PDMS Copilot 的 `embeddings.json` 没有复制过来（当前本机 Qwen3 模型目录也已不存在）。

## 验证

```bat
python -I tests\test_knowledge.py
python -I tests\test_knowledge_corpus.py
python -I tools\validate_knowledge_corpus.py
```

后者会检查：64 条唯一问答、代码块无 lint error、无已知坏模式、命令文档修正项、
11 组自然中文查询的 top-3 召回。

## 重建

```bat
python -I tools\build_copilot_knowledge.py        rem 重新生成 pdms-verified-qa.md
python -I tools\clean_copilot_knowledge_docs.py   rem 重新生成三个命令文档
```

两个脚本都从 `D:\AVEVA\Plant\PDMS12.1.SP4\PDCopilot\knowledge.json` /
`...\knowledge\*.md` 读取，并覆盖 `knowledge/` 对应的产物；改完重跑验证。

## 在 MCP 中生效

- 知识文件在服务启动时扫描；**新增文件**需要重启 MCP/ZCode。
- 已有文件内容修改会在每次 `pdms_knowledge` 检索时重新读取，无需重启。
- `PDMS_MCP_KNOWLEDGE_DIR` 可用 `;` 分隔多个目录；工作区 `knowledge/` 总是会被搜索。
