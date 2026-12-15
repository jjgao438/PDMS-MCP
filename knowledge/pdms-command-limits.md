# PDMS 命令行能力边界（重要约束）

> PDMS-MCP 知识库版本（2026-11-17 清洗）。原文件来自 PDMS Copilot 的实测知识；本版修正了段号/MATCH 边界/命令行 do-enddo 说明，并移除了 Copilot 专属的沙箱与自动回传描述。
> PDMS-MCP 适配：多行脚本用 `pdms_run_macro`（先 lint、写 GBK 宏、`$M` 执行）；写操作显式 `allow_write=true`；`!var` 不会自动回传，单值用 `pdms_eval`，宏内回读用 `$P $!var`（tty）或结果文件。

本文档是 PDMS/PML 命令生成的硬约束。**用户明确指出的关键事实：PDMS 命令行只识别 PML1 语法**，
且**有些操作无法通过命令行完成**。生成命令前请先对照本文。

## 一、命令行只接受 PML1 语法

PDMS 的命令行处理器（以及在宏文件、`$M` 宏里）执行的是 **PML1** 语法；PML2 的面向对象特性不能在这里直接使用。PDMS-MCP 中：`pdms_exec` 逐行送入命令行；多行 `do/if` 脚本必须用 `pdms_run_macro` 写成宏执行。

| 类别 | 命令行可用（PML1） | 命令行不可用（PML2，需做成文件加载） |
|---|---|---|
| 变量 | `!x = 1`、`!!global = 'a'` | — |
| 控制流 | 多行脚本块 `do ... enddo`、`if ... then ... endif`（**必须写成宏文件用 `$M` 执行**；`pdms_exec` 逐行送入时不认单行 `do/enddo`） | — |
| 错误处理 | `handle any ... endhandle`、`onerror golabel` | — |
| 字符串处理 | **函数式**：`REPLACE(s,a,b)`、`SUBSTRING(s,n,len)`、`PART(s,n,sep)`、`TRIM(s)`、`UPCASE(s)`、`AFTER(s,x)`、`BEFORE(s,x)`、`STRING(v)` | 方法式 `!s.replace()`、`!s.substring()` 属 PML2 风格，命令行不保证识别 |
| 用户自定义类型 | — | `define object ... endobject`、`define method ... endmethod` |
| 命名空间 | — | `using namespace`、PML2 的模块化写法 |
| 表单/对话框 | 只能调用**已加载**的表单（`show !!formname`） | 不能临时定义表单 |

**实践规则（生成命令时必须遵守）**：

1. 字符串处理**只用函数式**，不要用方法式：
   - ✅ `REPLACE('cat dog','cat','dog')` → `'dog dog'`
   - ✅ `SUBSTRING('abcdef',3,2)` → `'cd'`（第 3 个字符起取 2 个）
   - ✅ `PART('/PIPE45/B9',3,'/')` → `'B9'`（本机实测：前导 `/` 会产生一个空段，第 2 段是 `PIPE45`，第 3 段才是 `B9`）
   - ✅ `UPCASE('False')` → `'FALSE'`、`TRIM('10.3000','R','0')` → `'10.3'`
   - ❌ `!s.replace('a','b')`、`!s.substring(1,2)`（PML2 方法式，命令行不可靠）
2. 不要生成 `define object` / `define method` / `using namespace` 这类 PML2 结构；
   需要复杂逻辑时用命令行可执行的多语句脚本（`do`/`if` + 内置函数）。
3. 要在命令行里调用已有对象的方法，必须该对象**已由 .pmlobj 加载**；
   未加载时报 `Object does not have a member XXX`。

## 二、命令行无法完成的操作（必须人工或用替代路径）

| 操作 | 为什么不行 | 替代做法 |
|---|---|---|
| 用鼠标点选元素（`Id@`、`IdP@`、`Id Cursor`、`Id Ppoint`） | 需要人在图形窗口点击，宏里会挂起或取不到对象 | 改用**已知路径名**定位：`!e = /ZONE/PIPE-1`；或先 `Q MEMBERS` 查询拿到名字再操作 |
| 无规则的 `CHOOSE`（等级元件选择） | 会弹出选择器等待人工选择 | 必须给出选择规则：`CHOOSE All`、`CHOOSE Default`、`CHOOSE Rtext`/`Stex`/`Ttex`、`CHOOSE WITH STYP |EA|`、`CHOOSE SPEC /等级名 All` |
| 表单/对话框里的交互式设置 | 那些设置没有等价命令 | 用命令行等价命令（本文档与《PDMS常用命令》里列出的）；确实没有的只能人工做 |
| 需要确认弹窗的破坏性操作 | 弹窗会阻塞命令队列 | 换成不带确认的命令形式，或先做只读检查再执行 |
| 图形出图/标注的排版微调 | Draft 的标注、视图排版靠表单交互 | 命令行可做基础命令（`Q VSCAN`、`Q FIND` 等查询），排版交人工 |
| DICE 数据一致性检查 | 说明：独立于 PDMS 之外运行，没有 GUI | 在操作系统命令行运行独立程序，不是在 PDMS 命令行 |

## 三、生成命令时的自检清单

1. 只用 PML1 语法；字符串处理用函数式
2. **语句末尾不要加分号**：PML 不接受 `;` 结尾（`NEW PIPE /A;`、`!x = 1;` 都会报语法错误）
3. **关键字与数字之间必须有空格**：写 `from 1 to 10`，不能写 `from1 to10`
4. 名字必须以 `/` 开头：`NEW PIPE /HU-100-1` 正确，`NEW PIPE hu-100-1` 会失败
5. 不含 `Id@` / `IdP@`，元素一律用**路径名**或**查询结果**引用
6. `CHOOSE` 必须带规则（`All` / `Default` / `Rtext` / `WITH STYP |x|` / `SPEC /名 All`）
7. 一条语句一行；多语句脚本用 `do/if` 块整体提交，块关键字后面必须换行，
   语句与语句之间不能粘在一起，也不要把语句粘在块关键字后面（`then!p.NAME = ...`、
   `...endifenddo` 这种整行都不执行）。
   **围栏标签后面也要换行**：先写 ` ```pml ` 换行再写第一条语句。整段答案（连标签）
   挤成一行会被语法自检退回。被退回的形状（2026-09-22 22:59 / 23:43 两轮）是"整个脚本
   连围栏标签一起挤成一行"，这里**不再贴那种样例**——贴出来会被下一个模型当模板照抄。
   正确形状：

   ```pml
   NEW PIPE /PDC-NEW-4
   !t = !!CE.TYPE
   ```
8. **脚本要自包含：一次给全**——把完成任务所需的语句按顺序都写出来
   （同一个 ```pml 围栏）。只给一条查询说"回传后我再给下一步"的答案完不成任务，
   实跑回读判失败；查询只是人工确认手段，**不要塞进要执行的那段脚本块**
9. **不要用带 `*` 通配的 `MATCH` 做判断**（本机带 `*` 恒返回 0，条件永不成立、循环体不执行）；无通配子串匹配可用（`MATCH('abcdef','cd')` 返回 3），但类型过滤仍建议用精确比较：`if (!p.TYPE eq 'PIPE') then`
10. 破坏性操作（DELETE、批量改名）前先用只读查询确认范围（查询单独发，不混进执行块）
11. **集合/数组属性不能直接取成员属性**：`!!CE.MEMBERS.NAME` 是错的（数组没有 `.NAME`），
   要取名字得在循环里逐个取：`do !p values !!CE.MEMBERS … !n = !p.NAME … enddo`
12. 结果回传：PDMS-MCP 不自动读 `!var`。单值用 `pdms_eval`；宏内用 `$P $!var`（tty）或写结果文件；循环里先把计数变量置 0，循环内累加
13. 命令写不准就先查询确认，不要猜参数名

## 四、常用内置函数速查（PML1，命令行可用）

- 算术：`+ - * /`，连接符 `&`
- 比较：`EQ NE LT LE GT GE`；布尔：`NOT AND OR`
- 数字：`SIN COS TAN ASIN ACOS ATAN SQR（开方） POW（乘方） ABS LOG ALOG INT（取整） NINT（四舍五入） MAX MIN REAL`
- 字符串：`AFTER BEFORE LOWCASE UPCASE PART REPLACE STRING SUBS DSUBS TRIM`
- 示例：`30 * sin(45)`、`pow(20,2)`→400、`sqr(4)`→2、`!up = after(str(pos),'U')`
- ⚠️ **带 `*` 通配的 `MATCH` / `DMATCH` 在本机不能做判断**：`match('/SAMPLE-ADMIN','*ADMIN*')` 返回 `0`，`if (match(...)) then` 永不成立；无通配子串可用（`MATCH('abcdef','cd')` = 3），但判断类型/名字仍建议精确比较或直接 `REPLACE`。

## 宏里的 Handle Any 有作用域陷阱（实测 2026-09-22）

`Handle Any ... EndHandle` 用来吞掉错误、让脚本继续，但**块内的东西不会带出来**：

- **块内给变量赋值不保留**：`Handle Any` 里写 `!!tmpA = 'ok'`，块结束后读 `!!tmpA` 会报
  `(2,751) Variable !!TMPA does not exist`。所以"用变量记录这一步是否成功"这种写法在
  Handle 块里无效。
- **块内 `$P` 打印也不会输出**：块里的 `$P ...` 不出现在控制台/日志里。要在外面打印。
- **块内任意一条语句出错，错误被吞掉、宏继续跑，但块内它后面的语句看不到任何效果**。
  实测：`(!values)` 的语法错误让循环体一次都不执行、回读到的成员名单是空的；
  2026-09-22 22:31 的批次里，答案写成 `Q CE` + `NEW PIPE /X` 时 zone 回读为空、
  日志里一条报错都没有。所以**要执行的脚本块里只放真正要执行的操作语句**，
  确认用的查询不要混进去。

结论：**Handle Any 只用来包"允许失败、失败不许中断"的那一小段**（例如模型给的答案），
其它步骤（建站、建区、建前置对象、回读状态、打印结果）都放在块外——错误会以文本
打在控制台上，看得见、可诊断，也不会悄悄产生空状态。

## 答案放错地方 = 整条不生效：命令必须写在 Handle Any 块外（实测 2026-09-22）

2026-09-22 22:31 与 22:59 两轮实跑里，**所有**放进 `Handle Any` 块里的答案都没有生效，
而且日志里一条报错都没有：5 条新建答案（`Q CE`+`NEW EQUI /PDC-EQUI-1`、
`NEW PIPE /PDC-NEW-4`、`NEW EQUI /PDC-EQUI-3` …）跑完，zone 回读成员全是空的
（断言"成员数应为 1，实际 0"），PDMS 一句错误都不打——块把错误吞了。
**同一个 NEW 放在块外**就能建出对象：批量宏自己建前置对象用的就是块外的
`NEW PIPE /SBX1Copy-of-`，PDMS 回显 `PIPE /SBX1Copy-of-`、回读名册也能看到它。

所以定死的规则（训练器的实跑宏就是这么写的）：

| 语句 | 放哪 | 为什么 |
|---|---|---|
| PDMS 命令（`NEW`/`ADD`/`DELETE`、路径跳转 `/X/Y`、`Q …`） | **块外（裸写）** | 块内不生效；裸写失败时 PDMS 会打出自己的报错，日志能直接看到死在哪一条 |
| PML（`!x = …`、`do`/`if` 块） | 可以放 `Handle Any` 里 | PML 在块里确实执行（只是块内赋的值不保留）；块会吞掉语法错，少一条语句不致于中断整批 |
| 回读名册、`$P` 打印 | 必须在块外 | `$P` 在块里根本不输出，回读会得到空名单 |

宏里每条要执行的语句前面还会打一条 `$P PDC-CASE n STEP k <语句原文>` 标记：批处理中途
断掉时，日志里最后一条 STEP 就是死点，紧跟着的那行就是 PDMS 的原话。
（脚本挤成一行时 `$P` 标记的文本会被 lint 当作普通文本跳过，不计入 do/if 配对。）

## 非图形（tty）会话怎么起（实测）

```
D:\AVEVA\Plant\PDMS12.1.SP4\pdms.bat Design Sample SAMPLE/SAMPLE /SAMPLE -tty
```

- **模块名必须放在第一个参数**。写成 `pdms.bat Sample SAMPLE/SAMPLE /SAMPLE Design -tty`
  会起 mon 而不是 des，des 随后报 `Unable to open communications file` 直接退出。
- 命令从**标准输入**喂（一行一条，例如 `$M /路径/x.mac`），**标准输入关闭即自动退出**
  （日志里能看到 `PDMS_EXIT`，退出码 0），整个会话几秒钟。
- 输出走**标准输出**：`$P 文本`、命令回显、PDMS 的报错都在这条流里，是拿回状态最省事的
  通道（比截图、比读窗口文本都直接）。
- 这种会话里插件不加载（日志明确写 `Non Graphics Device (Appware will not be loaded)`），
  所以它适合当"瞎执行的劳工"，判断逻辑留在别处。

## 集合循环的关键字是 `values`，不是 `!values`（实测 2026-09-22）

- 正确：`do !p values !!CE.MEMBERS` / `do !s values !sessions`
- 错误：`do !p !values !!CE.MEMBERS` → `(47,15) CP: Syntax error`（指向 `!values`）

本机 PDMS 12.1 SP4 实测；用户自己的工具（PMLLIB\mypml 下的会话工具）用的也是不带 `!` 的
`values`。**这个错误很隐蔽**：如果循环被 `Handle Any` 包着，语法错误会被吞掉、脚本继续跑，
只是循环体一次都不执行（表现为"成员名单是空的"）。

## MATCH 的返回值与 `if` 条件（实测 2026-09-22）

- **不要用带 `*` 通配的 `MATCH` 做批量改名的前置判断**（实测 2026-09-22）：
  `match('/SAMPLE-ADMIN','/*')` 与 `match('/SAMPLE-ADMIN','*ADMIN*')` **都返回 0**（通配模式）；无通配子串匹配可用，但改名不需要前置判断，直接 `REPLACE` 即可。
  即条件永不成立 → 循环体一次都不执行、名字一个都改不了（但语法完全正确、静态检查全过）。
  这类"看着对、实际不生效"的答案要靠**真跑一遍再看结果**才能发现。
- `MATCH` 返回的是**数值**（不是布尔）；操作数是 unset 时整条 `if` 直接报
  `(2,758) Expression result not of expected type (BOOLEAN/REAL)`。
- 更危险的是**操作数是 unset**（例如未命名元素的 `NAME`）时，整条 `if` 直接报错、脚本中断。
- **可靠写法**（实测通过）：

```pml
!n = !m.NAME
if (!n.unset()) then
else
  if (SUBSTRING(!n,1,1) eq '/') then
    $P 名字以斜杠开头
  endif
endif
```

- 想去掉名字里的片段，**不要**用 `if (match(...))` 做前置判断：直接
  `!p.NAME = REPLACE(!p.NAME,'旧片段','')` 即可——名字里没有该片段时 REPLACE 是空操作，
  不匹配也不会出错。
