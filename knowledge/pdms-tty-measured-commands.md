# PDMS 常用命令：本机 tty 实测命令表

> PDMS-MCP 知识库版本（2026-11-17 清洗）。原文件来自 PDMS Copilot 的实测知识；本版修正了段号/MATCH 边界/命令行 do-enddo 说明，并移除了 Copilot 专属的沙箱与自动回传描述。
> PDMS-MCP 适配：多行脚本用 `pdms_run_macro`（先 lint、写 GBK 宏、`$M` 执行）；写操作显式 `allow_write=true`；`!var` 不会自动回传，单值用 `pdms_eval`，宏内回读用 `$P $!var`（tty）或结果文件。

来源：本机 2026-09-23 的 PDMS 12.1 SP4 tty 会话实测，逐行记录见 本机实测
§1「判定可用的回读值（实测清单）」与 §4「逐题映射（第 1 组·第 1–2 页）」。
只有本机真的跑过、拿到回读或拿到 PDMS 原话的写法才写在这里——自我训练的接地检查
（命令/属性必须有出处）就查这份表。**本机没测过的写法不要从这里推断。**

## 1. 查询类：实测有正向回读

| 命令 | 本机回读样例 |
|---|---|
| `Q ATT` | `Attributes` + `Name /100-B-1` + … + `Pspec /A3B`（PIPE 全表；EQUI/BRAN/ELBO/VALV 也抓到过） |
| `Q NAME` / `Q FULLNAME` | `Name /100-B-1` / `Name ELBOW 1 of BRANCH /100-B-1-B2` |
| `Q TYPE` | `Type PIPE` / `Type BRAN` / `Type ELBO` |
| `Q POS` / `Q PPOS` | `Position E 12490mm N 16000mm U 1300mm` / `Pposition …` |
| `Q POS WRT SITE` / `Q POS WRT /*` | `Position E …`（相对站点／相对世界；WRT 必须分写，`WRTSITE`/`WRTWORLD` 连写是语法错）。**相对世界坐标系就写 `Q POS WRT /*`**，别用未实测的分量属性（本机实测 `!!CE.POS.E`/`.N`/`.U` 报 `(2,759) Object does not have a member E/N/U`；PML 里取整串用 `STRING(!!CE.POS)`，形态 `E …mm N …mm U …mm WRT …`） |
| `Q ORI` / `Q ANGLE` | `Orientation Y is D and Z is W` / `Angle 90degree` |
| `Q ARRIVE` / `Q LEAVE` | `Arrive 1` / `Leave 2` |
| `Q PH` / `Q PT` | `Ppoint 1 of /V2-P1-B1` + `Bore 80mm` + `Direction U` + `Position …` + `Connect FBD` |
| `Q HREF` / `Q TREF` | `Href /D1201-N1` / `Tref /V105`（分支头/尾连到的元素） |
| `Q HCONNECT` / `Q TCONNECT` | `Hconnect FBD` / `Tconnect unset` |
| `Q HPOSITION`（BRAN） | `Hposition E 9630mm N 4010mm U 7970mm` |
| `Q FLOWDIRECTION`（BRAN） | `Flowdirection unset` |
| `Q MEM` | `Members` 列表 + 序号（分支反向时表头变 `Mback`） |
| `Q ORDER` | `Sequence 1` |
| `Q LOCK` | `Lock false` / `Lock true` |
| `Q DESC` / `Q TEMP` / `Q PURP` | `Description AABBCC` / `Temperature 150degC` / `Purpose PIPI` |
| `Q PSPEC` / `Q ISPE` / `Q TSPE` | `Pspec /A3B` / `Ispec /A3B` / `Tspec /A3B` |
| `Q SPREF`（管件） | `Spref /A3B/EA80`（PIPE 上没有该属性：`does not have attribute SPRE`） |
| `Q CATREF`（管件） | `Catref /AAEA200LL` |
| `Q EVAR PDMSDFLTS` | `Environment variable PDMSDFLTS :D:\AVEVA\Plant\Data12.1.SP4\pdmsui\DFLTS\` |
| `Q PROJECT` / `Q PROJECT CODE` | `Name Sample Project` / `ID Sample` / `Code SAM` |
| `Q LASTMOD` / `Q USERMOD` | `Lastmodified  3:20 20 Sep 2026` / `Usermodified <USER>` |
| `Q LIST` | `Listtypes TEXT BOUN EQUI PIPE STRU …`（本机 29 个类型名） |
| `Q OWNER` | `Owner /PDC-X1B` |
| `Q CREF` | `Cref Nulref`（本工程取不到实体；`GOTO CREF` 随后报 `(2,106) The current element cannot be =0/0`） |

## 2. 赋值/导航/改状态：实测生效

| 写法 | 本机回读 |
|---|---|
| `DESC 'AABBCC'` | `Q DESC` = `Description AABBCC` |
| `DESC \|AA'BB\|` | 描述文字里带单引号时用管道符包住整串，`Q DESC` = `Description AA'BB` |
| `TEMP 150` | `Q TEMP` = `Temperature 150degC` |
| `PURP PIPI` | `Q PURP` = `Purpose PIPI` |
| `PSPEC /A3B` / `ISPE /A3B` / `TSPE /A3B` | 三个 `Q …` 都回读 `/A3B`（新建 PIPE 不设等级时 `Q PSPEC` = `Pspec Nulref`） |
| `NEW PIPE /PDC-NEW-4` | 元素建立且可按名定位，`Q TYPE` = `Type PIPE` |
| `FIRST PIPE` / `LAST PIPE`（在 zone 上） | `Q NAME` = `/A-50-666` / `/150-A-57` |
| `FIRST BRAN` / `NEXT`（在 PIPE 上） | `Q NAME` = 该管道第 1 条 / 下一条分支（`BRANCH /100-B-1-B2` → `NEXT` = `/100-B-1-B3`） |
| `PREVIOUS` | 从第二条分支退回第一条：`Q NAME` = `/100-B-1-B2` |
| `SAME` | 回到上一次待过的那一层：`Q NAME` = `/100-B-1` |
| `END` | 回到上一级（zone `/PIPES` → 站点） |
| `GOTO SPREF`（从管件出发） | CE 变成等级项 `SPCOMPONENT /A3B/EA80` |
| `IL TUBE OF CE` | 命令被接受；本工程所有元件都没有隐含 TUBE（`(2,121) Implied tube does not exist`） |
| `PML TRACE ON` / `OFF` | 打开后每行带 `[9] …` 编号回显，关掉后消失 |
| `RENAME /REN100-A2`（`!!CE.NAME = '/REN100-A2'` 同效） | `Q NAME` = `/REN100-A2` |
| `UNNAME` | 去掉名字：`Q MEM` 里该成员只剩序号与 DBREF，不再有名字 |
| `REN ALL /REN100 /REN200` | 同一 zone 三个成员整体改名：`Q MEM` 全是 `/REN200-*`（实测 3/3） |
| `REORDER 3 BEFORE 1` | `Q MEM` 由 A,B,C 变 C,A,B（实测） |
| `REORDER 3 AFTER 1` | `Q MEM` 由 A,B,C 变 A,C,B（实测） |
| `LOCK CE` / `UNLOCK CE` | `Q LOCK` = `Lock true` / `Lock false` |
| `UNLOCK ALL` | 本会话全部解锁，之后各元素 `Q LOCK` 均为 `false`（实测被接受） |
| `ALPHA LOG /D:/…/x.log` … `ALPHA LOG END` | 文件真的生成，里面是这段命令回显（实测）。**写文件；路径先确认** |
| `OUTPUT '/D:/…/y.txt'` + 要记录的命令 + 无参 `OUTPUT` | 文件生成，内容含该命令的回显（实测 `INPUT BEGIN`、`NEW PIPE /100-B-1`） |
| `FILE /D:/…/z.txt` + `OUTPUT CE` + `FILE END` | 文件生成，头几行是 `INPUT BEGIN` + 当前元素信息（实测） |
| `SYSCOM 'cmd /c …'` | 独立进程真的跑起来（实测）。**可执行任意 OS 命令；不要通过 MCP 自动执行** |
| `GETWORK` / `SAVEWORK` | 被接受、不破坏已有元素；落库效果要换一个会话才看得见（本机实测）。**SAVEWORK 会写数据库，MCP 需用户确认** |
| `$R6` / `$R` | 被接受、会话不中断（本机不产生可见 trace 行，只能判"命令给出 + 无语法错"） |
| `COPY MEM 4 TO 10 OF /源` / `COPY MEM OF /源` | 源元素第 4–10 个成员 / 全部成员被拷到当前元素（实测 `COPY MEM OF` 正向；区间变体语法被接受） |
| `COPY MEM 4 TO 10 OF /100-B-8-B1 REN /旧 /新` | 拷进来的成员按 REN 规则改名（实测单独 `COPY MEM OF` + `REN` 的语义已验；组合命令语法被接受） |
| `COPY /源` | 把当前元素变成源数据的拷贝（名字不变、成员一起拷）：`Q DESC`/`Q PSPEC` 变源值、`Q MEM` 多出成员（实测） |
| `NEW PIPE /新名 COPY PRE` | 新元素存在且类型 = `PIPE`（实测 `/U3-NEW`） |
| `SETSTAR` + `NEW PIPE /新名 COPY *` | 名字存进 `*` 后新元素建立（实测无报错、`Q MEM` 里出现） |
| `ONERROR CONTINUE` | 坏命令之后宏继续往下跑（实测 `PDC-U4C-AFTER` 仍打印） |
| `ONERROR GOLABEL /ERROR0`（缺省设置） | 坏命令后报 `(46,23) PML: Label /ERROR0 not found` 且宏中断（实测，后续 `$P` 不再输出） |
| `Q FUNC`（zone） | `Function Piping - above grade`（实测在 `/PIPES` 上） |
| `MATCH('abcdef','cd')` | `3`（子串首次出现位置，1 基）；**不支持 `*` 通配**：`MATCH('abcdef','*cd*')` = `0`（实测）。带 `*` 不能用于条件判断 |
| `REAL('7.23 E 3 meters')` | `7230000`（本机把米换算成 mm；不是 7230） |
| `STRING(9*9 LT 100)`（字面量写法） | `(47,50) CP: Meaningless symbol(s) in command line`；**`!b = 9*9 LT 100` 这种“算术与比较混写在一行”的写法本机同样报 `(47,50)`**；可行的路线是先把布尔值单独赋给变量再 `STRING(!b)`——但本机还没取得“一行里怎么写比较表达式”的正向实测，写这类表达式时把算术与比较分开或加括号 |
| `after(STRING(!!CE.POS),'U')` | 形态 ` 1300.12mm WRT /100-B-1-B2`（随元素变；坐标分量取整串用 `STRING(!!CE.POS)`） |
| `PART('/PIPE45/B9',2,'/')` | `PIPE45`（前导 `/` 产生一个空段，第 3 段才是 `B9`；实测与讲义不同） |
| `QUIT` / `FINISH`（以及 `DESIGN` / `DRAFT` / `PARAGON` / `ISODRAFT` / `MONITOR` 模块切换） | 实测：`QUIT` 退回 Monitor、`FINISH` 结束会话，模块切换会离开 Design 会话。**会终止/切换 MCP 的 tty 会话；不要自动执行** |
| 实测打印的元素类型名 | `PIPE`、`BRAN`（支管，`Q FULLNAME` 里打印 `BRANCH`）、`ELBO`（`Q FULLNAME` 里打印 `ELBOW`）、`FTUB`（`FTUBE`）、`GASK`（`GASKET`）、`FLAN`（`FLANGE`）——这是 `Q TYPE` / `Q FULLNAME` 回读里实际出现的拼写 |
| `FORWARD` / `BACKWARD` / `BACK` | 分支方向：`FORWARD` → `Q MEM` 表头 `Members`、顺序 1..n；`BACKWARD` → 表头变 `Mback` 且顺序倒过来；`BACK` 效果与 `BACKWARD` 一致。**不要写 `REVERSE`**（本机无此实测出处）。**方向的回读通道只有 `Q MEM`**：`do !p values !!CE.MEMBERS` 的循环顺序**不随方向变** —— 2026-09-24 00:34 批内实测同一分支：前置 `Q MEM` 表头 `Mback` + 表体倒序、答案 `FORWARD` 后表头 `Members` + 正序，而两侧 `!!CE.MEMBERS` 的输出逐项相同（同一顺序、同一 DBREF）。要证明"方向被切过去了"就读 `Q MEM`，不要拿成员循环的顺序当判据 |
| `TAIL`（配合 `BACK`） | `BACK` + `TAIL` 后 `Q NAME` 仍停在 branch；再加 `NEW GASK CHOOSE ALL` 得到反向排列的新垫片（§4 第 4 组第 21 行实测） |
| `CONN` / `CONN TO NEXT` / `FCONN` / `FCONN TO NEXT` / `FCONN TO PT` | 「当前元件与前/后一个元件、分支尾」的连接：命令被接受，实测受孔径/定位限制报 `(7,42)`/`(7,23)`/`(7,14)`/`(2,113)`（§4 第 4 组第 22–26 行，判“命令给出且无语法错”） |
| `THR /C1101` / `THR E3000` / `THR NEX` / `THR PT` | 穿透/对齐定位（“沿…定位”）：`Q POS` 随之变化（§4 第 4 组第 34–37 行实测）。**拼写是 `THR`**（不是 `THRU`）；`NEX` 就是下一个元件（不是 `NEXT` 的误写） |
| `NEW REDU CHOOSE WITH STYPE CONC ABOR 100 LBOR 80` | 异径管：大头 `ABOR`、小头 `LBOR`（不是 `BORE2`/`LBORE`），实测 `REDUCER 1 of BRANCH …`（§4 第 4 组第 14 行） |
| `NEW FLAN CHOOSE DEFAULT` / `NEW FLAN CHOOSE SPEC /A3B ALL` | 缺省法兰 / 指定等级挑法兰（`ALL` 大写也接受），实测 `FLANGE 2 …` / `FLANGE 3 …`（§4 第 4 组第 16/17 行） |
| `CHOOSE AUTOCONNECT ON`（分写） | 被接受；连写 `Choose AutoConnectOn` 报语法错；tty 下报 `(61,115)`（§4 第 4 组第 9 行） |
| `DIR E` | `Q ORI` 变 `Y is E and Z is S`（实测；同时打 `(61,88) SPREF not found or unset` **警告不是失败**，§4 第 4 组第 27 行） |

## 3. 本机实测**不可用**的写法（题库里已按此调判据或标 STATIC）

| 写法 | 本机 PDMS 原话 |
|---|---|
| `Q ATT OF /100-B-1`（`Q ATT OF PIPE …` / `Q ATTRIBUTES OF …` 同） | `(47,15) CP: Syntax error`（都指向 `OF`）——查别的元素属性表只能先导航过去再 `Q ATT` |
| `Q DTXR`（PIPE） | `(2,201) Element PIPE /100-B-1 does not have attribute DTXR`（隐含属性查不了） |
| `Q CCON` / `Q CCONN` / `Q CONN` | `does not have attribute CCON` / `CP: Syntax error` |
| `Q PIN` | `(47,62) CP: Incomplete command line` |
| `Q HPOS`（PIPE/ELBO/VALV/NOZZ/EQUI/SUBE） | `does not have attribute HPOS`（只有 BRAN 有 `Hposition`） |
| `ALPHA REQUEST CLEAR` / `ADD CE` / `AUTO CE` / `REMOVE CE` / `REMOVE ALL` / `MARK CE` / `UNMARK CE` / `UNMARK ALL` | `(61,115) F&M: Invalid command when GRAPHICS OFF or no suitable view available`（tty 下不被接受） |
| `Choose AutoConnectOn`（连写） | `(47,15) CP: Syntax error`（拼写要分写成 `CHOOSE AUTOCONNECT ON`） |
| `SPOOL` / `POS PA P0` | `(2,111) Cannot access element type SPOOL` / `CP: Syntax error` |
| `FIRST BEAM` | `(47,15) CP: Syntax error`（BEAM 不是类型关键字） |
| `FIRST WALL`（在 STRUCTURE 上） | `(2,111) Cannot access element type WALL from the level of STRUCTURE /CABIN_FLOOR` |
| `MOVE … BEFORE …` / `MOVE … AFTER …` | `(47,15) CP: Syntax error`——成员重排要用 `REORDER 3 BEFORE 1` |
| `ORDER … BEFORE …` / `ORDER … AFTER …` | `(47,15) CP: Syntax error`——同上，重排的唯一实测写法是 `REORDER 3 BEFORE 1` |
| 属性式坐标：`!!CE.POS WRT /*`、`!!CE.POS.WRTSITE` | `(47,15) CP: Syntax error` / 本机未实测——POS 的 WRT 修饰只能跟在**查询**后面且必须分写（`Q POS WRT SITE`、`Q POS WRT /*`）；坐标一律用 `Q POS`／`Q PPOS` 回读，PML 里取整串用 `STRING(!!CE.POS)` |
| `!!CE.MARK` / `Q MARK` | `(2,805) MARK is not a valid attribute name`——标记状态在本机没有可读属性，标记类只能验"命令给出 + 会话不中断" |
| `!!CE.POS.E` / `!!CE.POS.N` / `!!CE.POS.U` | `(2,759) Object does not have a member E/N/U`——坐标回读用 `Q POS`／`Q PPOS`（`Position E …mm N …mm U …mm`）；PML 里取整串用 `STRING(!!CE.POS)`（本机形态 `E …mm N …mm U …mm WRT …`） |
| `LIMITS CE` | `(47,15) CP: Syntax error`——居中显示在本机是 `AUTO CE`（tty 下报 `(61,115)`） |

## 4. 命令词表补充（2026-09-23 23:25 实测）

以下关键字曾被训练门禁误判为“疑似编造”；逐个在本机 Design tty 会话里实测，结论如下——**只把真实存在的补进词表**：

| 关键字 | 实测命令 | 本机原话 / 回读 | 结论 |
|---|---|---|---|
| `PTREF` | `Q PTREF`、`!y = !!CE.PTREF`（CE=ELBOW） | `Ptref unset`（两次都回读成功、无报错）；BRANCH 上没有它（`(2,201) Element BRANCH /KWB1 does not have attribute PTRE`） | **真实**：元件上的 P 点参照属性，可 `!!CE.PTREF` 回读 |
| `PTAIL` | `Q PTAIL`（CE=BRANCH，也试过 CE=ELBOW）；`CONN PTAIL TO LAST MEM` | `Ppoint 2 of /KW2B1` + `Bore 0mm` + `Direction E` + `Position E 0mm N 0mm U 0mm` + `Connect Unset`；`CONN PTAIL TO …` 与 `CONN PT TO …` 报同一条语义错 `(7,23)` | **真实**：分支尾点，`Q PTAIL` 等价 `Q PT` |
| `RTEXT` | `NEW GASK CHOOSE RTEXT`（分支上，`PSPEC /A3B`） | 元素真的建出来：`GASKET 1 of BRANCH /KWB1`，`Q TYPE` = `Type GASK` | **真实**：CHOOSE 的"描述文字"规则 |
| `REDUCER` | `NEW REDUCER /KWRED1` | `REDUCER /KWRED1`，`Q TYPE` = `Type REDU`（与 `NEW REDU` 同效） | **真实**：类型关键字 `REDU` 的全拼写法 |
| `NEX` | `THR NEX` | `Q POS` 随之变化 | **真实**：`NEX` 就是"下一个元件"，不是 `NEXT` 的误写 |
| `REVERSE` | `REVERSE`（CE=BRANCH） | `(47,15) CP: Syntax error` + `^^REVERSE`（宏第 18 行） | **不真实**：本机没有这条命令；方向转换写 `FORWARD` / `BACKWARD` / `BACK` |
| `BORE2` | `Q BORE2`（CE=ELBO 与 REDU 各一次） | `(2,201) … does not have attribute BORE`（PDMS 把属性名截到 4 字符） | **不真实**：异径管口径是 CHOOSE 的参数 `ABOR`（大头）/ `LBOR`（小头），不是可查询属性 |

同样实测到的旁证（避免再被误判）：

- `ORIENTATE` 是**存在**的命令（本机原话 `(61,18) Default orientation cannot be found. Previous element either not positioned and oriented or not selected.`——语义错，不是语法错）；`ORI` 是它的短写。
- `DIR AND P3 IS U45E` 被接受（同一条 `(61,18)`）；**`P3 U45 E` 是语法错**（`(47,15) CP: Syntax error`）。
- `NEW REDU CHOOSE WITH STYPE CONC ABOR 100 LBOR 80` 真的建出元件（`REDUCER 2 of BRANCH /KW2B1`）；`Q ABOR` / `Q LBOR` / `Q BORE` / `!!CE.BORE = 100` 在异径管上全部报错（`does not have attribute` / `(2,794) Cannot assign to attribute. Object must be of type <BORE>` / `(2,7) UDA not found`），说明这两个词只作 CHOOSE 的参数用。
- `NEW ELBO CHOOSE ALL`、`NEW GASK CHOOSE RTEXT` 都会先把元件建出来，再打一条 `(61,115)` 图形限制**警告**；判定看元素是否出现、`Q TYPE` 是否对。
- `MOVE PTAIL BY 1000` 报 `(2,113) List exhausted for BRANCH …`——`PTAIL` 能被解析，但移动分支尾的实测写法是 `POS PT THRO U 1200` / `POS PT DISTANCE 1000`。

## 5. 规范写法速查（照这个写，别自己另创拼法）

同一类任务容易写出不同拼法，下面按族给出本机实测的规范写法：

> 下表“出处”列的 `§4` 是原始实测记录编号，仅作溯源，可忽略；以命令本身的实测结论为准。

| 族 | 规范写法 | 出处 |
|---|---|---|
| 分支方向 | `FORWARD`（正向）/ `BACKWARD`（反向）/ `BACK`（与 BACKWARD 同效，实测）。回读看 `Q MEM`：正向表头 `Members`，反向表头 `Mback`。**不要写 `REVERSE`**（`(47,15)` 语法错） | §4 第 4 组第 18/19/20 行 + 本机 2026-09-23 23:25 实测 |
| 反向配管 | 先 `BACK`（或 `BACKWARD`）再选元件：`BACK` + `NEW ELBO CHOOSE ALL`；从分支尾配管用 `BACK` + `TAIL` + `NEW GASK CHOOSE ALL` | §4 第 4 组第 20/21 行 |
| 连前/后一个元件 | `CONN`（连前一个）/ `CONN TO NEXT`（连后一个）；强制连接 `FCONN` / `FCONN TO NEXT` / `FCONN TO PT`。受孔径/定位限制时报 `(7,42)`/`(7,23)`/`(7,14)`，都是语义错、不是拼写错 | §4 第 4 组第 22–26 行 |
| 分支收尾 | `CONN PT TO LAST MEM`（前置：最后一个元件已定位定向，否则 `(7,23)`），回读看 `Q TREF`/`Q TCONNECT`；再要"尾端前移/穿过"用 `POS PT DISTANCE 1000`、`POS PT THRO U 1200` | §4 第 4 组第 8/41/42 行 |
| 定位点对齐（THR 族） | `THR /参照物`、`THR E3000`（绝对高度）、`THR NEX`（下一个元件）、`THR PT`（分支尾）——**拼写是 `THR`**，`NEX` 就写 `NEX` | §4 第 4 组第 34–37 行 |
| 距离定位（DIST 族） | `DIST 1000`（沿出口方向）、`DIST 200 FROM /目标`、`DIST 1000 TO NEXT`；分支头 `POS PA DIST 100 FROM PL OF PREV` / `… OF LAST MEM` | §4 第 4 组第 38–40/43/44 行 |
| 外轮廓 / 管底定位 | `CLEA 500`；`DIST 30 INFRONT /墙`、`DIST 125 BEHIND /墙`、`DIST 35 ONTO /梁`、`DIST 125 UNDER /梁`；管底 `BOP ONTO /目标`、`BOP 50 ONTO /目标` | §4 第 4 组第 45–51 行 |
| 方位与出入口点 | `DIR E`（出口方向，同时改 Angle）、`DIR AND P3 IS U45E`（P3 方向）、`ORI`（入口指向前一元件出口）、`ROTATE BY 90`、`ARR 1 LEAV 3`、`FLIP`（Arrive/Leave 互换）。**不要写 `P3 U45 E`、`ROTATE BY E -90`**（都是 `(47,15)`/`(47,62)`） | §4 第 4 组第 27–33 行 + 本机 2026-09-23 23:25 实测 |
| 循环 | `do !p values !!CE.MEMBERS` … `enddo`——关键字是 `values`，**不是 `!values`** | 本文件 §2、`pdms-command-limits.md` |
| 判断字符串 | 不要用 `MATCH` 做条件（带 `*` 恒 0）；按类型过滤写 `if (!p.TYPE eq 'PIPE') then`，按名字片段直接 `REPLACE` | 本文件 §2 与 `pdms-command-recipes.md` |
| 前置条件 | 上面所有"沿…定位/定向"的命令都要求参照元件**已定位定向**，否则本机报 `(61,18) Default orientation cannot be found…`、`(61,42) Default movement direction not available…`、`(2,113) List exhausted…`——先定位再定向，再执行这些命令 | 本机 2026-09-23 23:25 实测 |

