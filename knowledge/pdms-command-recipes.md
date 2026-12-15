# PDMS 批量操作配方（PML1，语法经用户实机纠正）

> PDMS-MCP 知识库版本（2026-11-17 清洗）。原文件来自 PDMS Copilot 的实测知识；本版修正了段号/MATCH 边界/命令行 do-enddo 说明，并移除了 Copilot 专属的沙箱与自动回传描述。
> PDMS-MCP 适配：多行脚本用 `pdms_run_macro`（先 lint、写 GBK 宏、`$M` 执行）；写操作显式 `allow_write=true`；`!var` 不会自动回传，单值用 `pdms_eval`，宏内回读用 `$P $!var`（tty）或结果文件。

本文件是可直接执行的操作写法，规则来自用户实机纠正，**优先级高于任何手册描述**。

## 先记住四条硬规则

1. **一条命令 = 一条完整语句，一条语句一行**。命令行按行读：每一行就是一条语句
   （系统会把围栏里的语句按行依次送进 PDMS，循环/判断块写成宏文件执行），绝不能把两条语句写在一行：
   `!n = 0 do … enddo` 这样"赋值 + 循环"挤在一起会整条失败；`then!p.NAME = ...`、
   `...endifenddo` 这种把语句粘在块关键字后面的写法，整行都不执行。
   （"一条一行"说的是**格式**，不是"一次只能给一条、其余等用户回传"——见下面第 4 条硬规则。）
2. **需要循环/判断时写成多行脚本块**（`do … enddo` / `if … then … endif` 各占一行）。
   PDMS-MCP 用 `pdms_run_macro`：先 lint，通过后写成 GBK 宏文件用 `$M` 执行；`pdms_exec` 按行送入命令行，不能跑单行 `do/enddo`。
3. **先跳转到目标层级再操作**：直接输入名字就行（如 `/SBX-COPILOT/SBXZ`），不要写 `CE /X/Y`。
4. **答案要自包含**：把完成任务所需的语句按顺序全部写出来（同一个 ```pml 围栏、一条一行）。
   只给一条查询、说"回传后我再给下一步"的答案，在实跑回读里一定判失败（2026-09-22 实测：
   8 道题里 4 道只给了查询，回读到的状态一个字都没变）。查询只是给人看的确认手段，
   不要放进要执行的那段脚本里——脚本块里一条语句出错，它后面的语句就看不到任何效果，
   而日志里可能一条报错都没有。

## 配方1：去掉名字里的片段（如 Copy-of-）

```pml
do !p values !!CE.MEMBERS
  !p.NAME = REPLACE(!p.NAME,'Copy-of-','')
enddo
```

要点：
- 执行前把**当前元素（CE）放到目标 ZONE** 上；`!!CE.MEMBERS` 只列直接成员
- `REPLACE(s,旧,新)` 做替换；名字里没有该片段时是空操作，**不需要**前置判断
- **循环按普通多行写，外面不要包 `Handle Any` / `EndHandle`**：实测（2026-09-23 tty 批次）
  包在错误处理块里的语句在 PDMS 里**不产生任何效果**——5 道改名题的循环都包在里面，
  回读时三个名字原封不动，日志里一条报错都没有。PDMS-MCP 中 `OWNER`/`WORLD`/`KILL`/`NEW SITE` 属于高风险写操作，不要放进自动执行的配方；确认层级用 `!t = !!CE.TYPE` / `!n = !!CE.NAME`。
- 只想改某一类元素就加**精确**类型判断：
  ```pml
  do !p values !!CE.MEMBERS
    if (!p.TYPE eq 'PIPE') then
      !p.NAME = REPLACE(!p.NAME,'Copy-of-','')
    endif
  enddo
  ```
  **不要**写 `if (match(!p.TYPE,'*PIPE*')) then`——本机带 `*` 的 MATCH 恒返回 0，条件永不成立，
  循环体一次都不执行（看着对、实际一个名字都没改；实测 2026-09-22，见文末）
- 新名字必须**同级唯一**，否则报 name already used 并中断

想看改了几条，把计数放进变量（在脚本块里逐条累加）：

```pml
!n = 0
do !p values !!CE.MEMBERS
  !p.NAME = REPLACE(!p.NAME,'Copy-of-','')
  !n = !n + 1
enddo
```

## 配方2：先看清有哪些成员与名字（先查后改）

```pml
Q MEMBERS
```

或者用循环逐个取名字（数组不能直接 `!!CE.MEMBERS.NAME`）：

```pml
!!names = ''
do !m values !!CE.MEMBERS
  !!names = !!names & !m.NAME & '|'
enddo
```

注意：这类查询是**给人看的确认**（破坏性操作前确认范围是对的），但它不能单独构成答案——
回答里必须同时给出真正执行操作的语句；而且不要把 `Q …` 塞进要执行的那段脚本块里。

## 配方3：按规则批量重命名（管径-序号）

```pml
!i = 0
do !p values !!CE.MEMBERS
  if (!p.TYPE eq 'PIPE') then
    !i = !i + 1
    !p.NAME = !p.ABORE & '-B-' & STRING(!i)
  endif
enddo
```

## 配方4：批量删除某类型元素（谨慎，先确认范围）

```pml
do !p values !!CE.MEMBERS
  if (!p.TYPE eq 'PIPE') then
    !p.DELETE()
  endif
enddo
```

删除不可撤销，跑之前先 `SAVEWORK`（注意：`SAVE` 不是命令行命令，本机报 CP Syntax error）；元素若还在图形显示列表里（`ADD CE` 过）PDMS 可能拒绝删除，先 `REMOVE ALL`。**先按类型过滤**，否则会把同级其它类型一起删掉。

## 配方5：在循环里新建元素（名字必须每条不同）

```pml
do !i from 1 to 3
  !n = '/SBX' & STRING(!i)
  NEW PIPE $!n
enddo
```

同名冲突就建不出来，所以循环内要拼不同的名字。

## 配方6：在当前 zone 下新建一个元素（名字必须唯一）

```pml
NEW PIPE /PDC-NEW-1
```

```pml
NEW EQUI /PDC-EQUI-1
```

要点：
- 类型关键字用 `PIPE` / `EQUI`（实测 `NEW EQUI /名` 被识别成 EQUIPMENT；若报未知类型再试全称）
- 名字必须以 `/` 开头；新元素建在**当前元素（CE）**之下，所以先把 CE 放到目标 ZONE（`/目标ZONE`）
- 名字在整个层级里必须唯一：重名报 `(41,12) Name /X already used`
  （实测：不同 ZONE、不同类型也算重名——`PIPE /SBX1Copy-of-` 存在时 `NEW EQUI /SBX1Copy-of-` 同样被拒）
- 名字被占用时**换一个没被占用的名字**再建，不要反复重试同一个名字

## 常见写法错误（日志复盘发现，务必避免）

| 错误写法 | 后果 | 正确写法 |
|---|---|---|
| `!n = 0 do !p values !!CE.MEMBERS … enddo` | 赋值与循环挤一行 → 整条失败 | 拆成多行脚本块 |
| 单行 `do … enddo` | 命令行不认 | 多行脚本块（走宏） |
| 语句外面包 `Handle Any` / `EndHandle` | 实测块内语句不产生任何效果（改名循环一个名字都没改、也没有报错，2026-09-23） | 去掉错误处理块，多行脚本块直接写 |
| `!o = !!CE.OWNER.NAME`、`WORLD`、`BACKWARD`/`FORWARD`、`KILL`、`NEW SITE` | PDMS-MCP 中属高风险写操作/不建议自动执行（不再是 Copilot 的沙箱拦截） | 确认层级写 `!t = !!CE.TYPE` / `!n = !!CE.NAME`；换层级直接输入 `/路径` |
| `then!p.NAME = ...` / `...endifenddo` | 两条语句粘一行，整行都不执行 | 块关键字（then/else/endif/enddo）后换行 |
| `if (match(!p.TYPE,'*PIPE*')) then` | 本机带 `*` 的 MATCH 恒为 0，条件永不成立、一个字都不改 | `if (!p.TYPE eq 'PIPE') then` |
| 只给 `Q CE MEMBERS` 然后说"回传后我再给下一步" | 完不成任务，实跑回读判失败 | 把查询和操作一次写全（同一个围栏） |
| `!x = 1;` 或 `NEW PIPE /A;` | 语句末尾的分号被当语法错误 | **不要分号**：`!x = 1` |
| `do !i from1 to10` | 关键字与数字粘连 → 语法错误 | `do !i from 1 to 10` |
| `NEW PIPE hulq` | 名字没以 / 开头 | `NEW PIPE /HULQ` |
| `NEW PIPE /已被占用的名字` | `(41,12) Name /X already used`（层级内重名） | 换一个没被占用的名字 |
| `!names = !!CE.MEMBERS.NAME` | 数组没有 .NAME 属性 | 循环里逐个取 `!n = !m.NAME` |
| `!n = !!CE.MEMBERS.SIZE()` | 数组没有这样的属性/方法 | 用循环逐个计数 |
| `CE /X/Y` | 多余关键字 | 直接输入 `/X/Y` |
| `!p.NAME = !p.NAME + 'copy'` | 字符串拼接要用 `&` | `!p.NAME = !p.NAME & 'copy'` |

## 通用规则

1. **一条语句一行**（格式要求）；脚本本身要**自包含**：一次给全完成任务所需的语句，执行完再给下一步
2. 循环/判断按**多行脚本块**写；PDMS-MCP 用 `pdms_run_macro` 先 lint，再写 GBK 宏执行
3. 字符串只用 PML1 函数式：`REPLACE / SUBSTRING / PART / TRIM / UPCASE / LENGTH / STRING`；
   **不要用带 `*` 通配的 `MATCH` 做条件判断**（本机带 `*` 恒返回 0；无通配子串可用但不建议用于条件）
4. 结果回传：PDMS-MCP 不自动读 `!var`。单值用 `pdms_eval`；宏内用 `$P $!var`（tty）或结果文件。不要依赖 Copilot 的 `!!pdcResult` 机制
5. 破坏性操作（DELETE、批量改名）前先用查询确认范围，并且**按类型过滤**（精确比较，不用带 `*` 的 MATCH）
6. 元素用**路径名**或查询结果引用，不要用 Id@ / IdP@（需要鼠标点选）
7. 新名字/新元素名必须**层级内唯一**
8. PDMS-MCP 中这些配方是写操作：`pdms_run_macro` + `allow_write=true`；破坏性配方先只读确认范围，且不要由 agent 自动确认

## MATCH 的返回值与 `if` 条件（实测 2026-09-22，务必按此写）

- **不要用带 `*` 通配的 `MATCH` 做任何判断**：本机实测 `match('/SAMPLE-ADMIN','/*')`、
  `match('/SAMPLE-ADMIN','*ADMIN*')` **都返回 0**（通配模式）；无通配子串可用（`MATCH('abcdef','cd')` = 3），但条件判断仍建议精确比较或直接 `REPLACE`，
  循环体一次都不执行 —— 语法完全正确、静态检查全过，但**一个名字都不会改**。
  2026-09-22 22:03 的训练批次就是这样失败的：答案用 `if (match(!p.NAME,'*Copy-of-*')) then`
  过滤，回读时三个 fixture 名字原封不动。
- **该写什么**：
  - 按类型过滤 → **精确比较**：`if (!p.TYPE eq 'PIPE') then`（想同时匹配 BRANCH 就写
    `if (!p.TYPE eq 'PIPE' or !p.TYPE eq 'BRANCH') then`）
  - 去掉名字里的片段 → **不要前置判断**，直接 `!p.NAME = REPLACE(!p.NAME,'旧片段','')`，
    名字里没有该片段时 REPLACE 是空操作，不匹配也不会出错
- `MATCH` 返回的是**数值**（不是布尔）；操作数是 unset 时整条 `if` 直接报
  `(2,758) Expression result not of expected type (BOOLEAN/REAL)`，脚本中断。
- 真要判断一个字符串（例如未命名元素的 `NAME`）时，先取值再判 unset，**可靠写法**（实测通过）：

```pml
!n = !m.NAME
if (!n.unset()) then
else
  if (SUBSTRING(!n,1,1) eq '/') then
    $P 名字以斜杠开头
  endif
endif
```
