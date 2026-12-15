# PDMS 实测命令问答（tty 验证）

> 来源：`D:\AVEVA\Plant\PDMS12.1.SP4\PDCopilot\knowledge.json`，从 175 条 `ttyverified` 问答中按问题去重，保留 64 条；原库另有 6 条 `selfqa` 问答，其中 `k498` 使用了错误的循环关键字和带通配的 `match` 写法，已整体剔除。

> 每条都在独立 PDMS 12.1 SP4 `-tty` 会话里实跑并回读过；路径、元素名（如 `/100-B-1`、`/PIPES`、`/W2-P1`、`/PDC-*`）都是**示例**，执行前换成你的项目路径。

> **PDMS-MCP 适配**：这些答案原本由 Copilot 自动读取 `!变量`；PDMS-MCP 不会自动回传局部变量。
> 单值回读请用 `pdms_eval`（例如 `pdms_eval("!!CE.NAME")`），循环/多语句请写入 `.mac` 后用 `pdms_run_macro`，并在宏里用 `$P $!var`（tty）或结果文件回读。
> 标为“写操作”的配方必须显式 `allow_write=true`；标为“高风险/破坏性”的先只读确认范围。


## 查询与表达式

关键词：查询 查看 属性 Q ATT Q LIST Q MEM Q PSPEC MATCH 表达式 追踪 PML TRACE 只读

### 现在要看管道 /100-B-1 的全部属性和等级，可光标不在它上面；给出能直接执行、屏幕上看得到它属性表的做法。

- 实测：k689 / 2026-09-24 10:24
- 类型：只读/会话状态

```pml
/100-B-1
!n = !!CE.NAME
!t = !!CE.TYPE
Q ATT
Q PSPEC
```

- 先导航到目标元素，再查属性表；`Q ATT` 列出该元素的全部属性。
- 管道用 `Q PSPEC` 看等级（实测 `Q SPREF` 只适用于管件；PIPE 上没有该属性）。
- 原答案在 PIPE 上写 `Q SPRE`，本机不可靠；此处已按 `pdms-tty-measured-commands` 修正。


### 报出当前 zone /PIPES 下可以新建哪些类型的元素。

- 实测：k721 / 2026-09-24 00:22
- 类型：只读/会话状态

```pml
Q LIST
```

`Q LIST` 返回本机可用的元素类型列表（实测 `Listtypes TEXT BOUN EQUI PIPE STRU …`，29 个类型）。
不要用遍历 `!!CE.MEMBERS` 的方式推断“可以新建哪些类型”——那只能看到已有成员的类型，不是可创建类型。


### 报出当前元素（zone /PIPES）的成员清单。

- 实测：k1023 / 2026-09-23 08:36
- 类型：只读/会话状态

```pml
/PIPES
!s = ''
do !p values !!CE.MEMBERS
!s = !s & !p.TYPE & ' ' & !p.NAME & ' | '
enddo
!t = !!CE.TYPE
!n = !!CE.NAME
```

跳到 zone 并遍历其直接成员，拼接类型与名字：

回读 `!s` 即成员清单（按顺序的 `类型 名字 |`），`!t`/`!n` 确认当前元素确实是 ZONE `/PIPES`；若 `!s` 为空，说明该 zone 下没有直接成员。


### 光标停在 /100-B-1 这条管道上，把它当前的全部属性一次列出来。

- 实测：k1275 / 2026-09-24 10:24
- 类型：只读/会话状态

```pml
/100-B-1
!n = !!CE.NAME
!t = !!CE.TYPE
Q ATT
```

直接跳到该管道，再打印属性表并回读名字/类型确认：

- 第 1 行把光标（CE）落到 `/100-B-1`，属性表随即打印到命令行窗口；
- `!n` / `!t` 回读确认当前元素的名字与真实类型；
- 若第 1 行报名字不唯一或找不到，把第 1 行换成完整路径（如 `/站点/区/100-B-1`）再执行一次。


### 用 match 判断 zone /PIPES 的 Func 里有没有 'Piping'，给出返回值和比较结果。

- 实测：k1006 / 2026-09-23 08:36
- 类型：只读/会话状态
- 注意：MATCH 只支持无通配子串；带 `*` 恒 0，不要用于条件判断。

```pml
/PIPES
!f = !!CE.FUNC
!m = MATCH(!f,'Piping')
!b = !m GT 0
!r = STRING(!b)
```

回读：`!m` 是 'Piping' 首次出现的字符位置（1 基，0 表示不含）；`!b`/`!r` 是 `!m GT 0` 的布尔结果。
**MATCH 的边界**：本机只支持“无通配子串”匹配，返回位置；带 `*` 通配（如 `'*Piping*'`）恒返回 0。
做类型/名字条件判断时不要用带通配的 MATCH，改用 `if (!p.TYPE eq 'PIPE') then` 或直接 `REPLACE`。


### 打开 PML 追踪，执行一条赋值语句，再关掉追踪；要求日志里能看出哪一段是追踪输出。

- 实测：k791 / 2026-09-24 00:23
- 类型：只读/会话状态

```pml
PML TRACE ON
!pdcx = 123
!pdcx = !pdcx + 1
PML TRACE OFF
!pdcx = !pdcx
```

`PML TRACE ON` 与 `PML TRACE OFF` 之间那两条赋值语句的展开过程就是追踪输出段，起止由这两条命令自身的回显界定；最后一条在追踪关闭后执行，用于回读变量值（应为 124）。



## 新建与改名

关键词：新建 创建 改名 重命名 名字 NEW PIPE NEW EQUI NEW BRANCH RENAME REPLACE 批量 循环

### 在当前 zone 下新建一个 pipe 叫 PDC-NEW-1

- 实测：k653 / 2026-09-23 00:16
- 类型：写操作（需 allow_write=true）

```pml
!cur = !!CE.NAME
!typ = !!CE.TYPE
NEW PIPE /PDC-NEW-1
!n = !!CE.NAME
!t = !!CE.TYPE
```

在当前 CE 下新建该管线，并回读确认：

若 `/PDC-NEW-1` 提示 `(41,12) Name already used`，说明该名字已被占用，改用下一个可用名字（如 /PDC-NEW-2）重发即可。


### 在当前 zone 下新建一个名字叫 PDC-NEW-2 的 pipe

- 实测：k674 / 2026-09-23 00:32
- 类型：写操作（需 allow_write=true）

```pml
NEW PIPE /PDC-NEW-2
!n = !!CE.NAME
!t = !!CE.TYPE
```


### 在当前 zone 下新建一个设备叫 PDC-EQUI-1

- 实测：k675 / 2026-09-23 00:32
- 类型：写操作（需 allow_write=true）

```pml
NEW EQUI /PDC-EQUI-1
!n = !!CE.NAME
!t = !!CE.TYPE
```

若提示 `(41,12) Name /PDC-EQUI-1 already used`，说明该名字已被占用，改用 /PDC-EQUI-2 重发。


### 在当前 zone 下新建一条管道 /PDC-NEW-9，并报出它的类型。

- 实测：k700 / 2026-09-23 02:24
- 类型：写操作（需 allow_write=true）

```pml
NEW PIPE /PDC-NEW-9
!n = !!CE.NAME
!t = !!CE.TYPE
```

若提示 `(41,12) Name /PDC-NEW-9 already used`，说明名字已被占用，改用 /PDC-NEW-10 重发。


### 在当前 zone 下新建一条管道 /PDC-NEW-4，并报出它的类型。

- 实测：k705 / 2026-09-24 00:22
- 类型：写操作（需 allow_write=true）

```pml
NEW PIPE /PDC-NEW-4
!n = !!CE.NAME
!t = !!CE.TYPE
```

执行后 `!n` 为新建管道的名字（应为 `/PDC-NEW-4`），`!t` 为其实际类型。若提示 `(41,12) Name /PDC-NEW-4 already used`，说明该名字已被占用，改用 `/PDC-NEW-5` 重发。


### 在当前 zone 下新建管道 /PDC-P1，把它的等级设成工程里真实存在的 /A3B，回读等级。

- 实测：k1106 / 2026-09-24 00:22
- 类型：写操作（需 allow_write=true）

```pml
NEW PIPE /PDC-P1
!n = !!CE.NAME
!t = !!CE.TYPE
!!CE.PSPEC = /A3B
!p = !!CE.PSPEC.NAME
```

说明：
- `NEW PIPE /PDC-P1` 在当前 zone 下建管道，`!!CE` 即为新管道。
- `!!CE.PSPEC = /A3B` 设置等级；若 `/A3B` 在本工程不存在会报错，需先查实际等级名。
- 若报 `(41,12) Name /PDC-P1 already used`，换一个未占用的名字重发。
- 回读：`!n` 名字、`!t` 类型、`!p` 等级名（应为 `/A3B`）。


### 在管道 /PDC-P1 下新建一个分支（分支自动继承管道等级），回读分支的等级。

- 实测：k1172 / 2026-09-24 00:22
- 类型：写操作（需 allow_write=true）

```pml
/PDC-P1
NEW BRANCH /PDC-B1
!n = !!CE.NAME
!t = !!CE.TYPE
!p = !!CE.PSPEC.NAME
```

分支 `/PDC-B1` 建在管道 `/PDC-P1` 下，等级随管道继承；`!p` 即回读到的等级名（应为 `/A3B`）。若提示 `(41,12) Name /PDC-B1 already used`，改用未占用的名字（如 `/PDC-B2`）重发。


### 把当前这条管道改名为 /REN100-A2，并回读名字。

- 实测：k764 / 2026-09-24 00:22
- 类型：写操作（需 allow_write=true）

```pml
!!CE.NAME = '/REN100-A2'
!n = !!CE.NAME
```

回读 `!n` 应为 `/REN100-A2`；若报 `(41,12) Name /REN100-A2 already used`，说明该名字已被占用，换一个未占用的名字重发即可。


### 把当前 zone 下所有以 /REN100 开头的名字整体改成以 /REN200 开头，然后回读成员清单。

- 实测：k753 / 2026-09-24 00:22
- 类型：写操作（需 allow_write=true）

```pml
do !p values !!CE.MEMBERS
!p.NAME = REPLACE(!p.NAME,'/REN100','/REN200')
enddo
!s = ''
do !p values !!CE.MEMBERS
!s = !s & !p.TYPE & ' ' & !p.NAME & ' | '
enddo
```

改名 + 回读成员清单，一次写完：

说明：
- `REPLACE` 只对含 `/REN100` 的名字生效；路径名中只有一个 `/`，所以等价于“开头前缀”替换，其余名字不受影响。
- 只处理当前 zone（`!!CE`）的**直接成员**。若光标不在 zone 上，先输入 zone 路径名（如 `/ZONE-A`）跳过去再执行。
- 回传的 `!s` 即改名后的成员清单；若清单里仍有 `/REN100` 开头的名字或清单不全，说明它们在子层级，我再给 collect 收集整层的写法。


### 把当前 zone 下所有设备名字里的 Copy-of- 去掉

- 实测：k654 / 2026-09-23 00:16
- 类型：写操作（需 allow_write=true）

```pml
do !p values !!CE.MEMBERS
if (!p.TYPE eq 'EQUI') then
!p.NAME = REPLACE(!p.NAME,'Copy-of-','')
endif
enddo
do !p values !!CE.MEMBERS
if (!p.TYPE eq 'EQUIPMENT') then
!p.NAME = REPLACE(!p.NAME,'Copy-of-','')
endif
enddo
do !p values !!CE.MEMBERS
!n = !p.NAME
enddo
```

当前 zone 直接成员里设备类型可能是 EQUI 或 EQUIPMENT，两种都覆盖，只改含 `Copy-of-` 的名字：

说明：
- `REPLACE(!p.NAME,'Copy-of-','')` 只删名字里的 `Copy-of-` 片段，不含该片段的设备名不受影响。
- 第三个循环用于回读改名后的成员名（`!n` 返回最后一个成员名）。若你要逐个核对，把执行结果发我，我再给逐条列名的写法。

如果执行后仍有带 `Copy-of-` 的设备，说明它们不是当前 zone 的直接成员（在子层级里），告诉我，我改用按层级收集的写法。


### 把当前 zone 下所有设备名字里的 Copy-of- 替换成空

- 实测：k673 / 2026-09-23 00:32
- 类型：写操作（需 allow_write=true）

```pml
do !p values !!CE.MEMBERS
if (!p.TYPE eq 'EQUI') then
!p.NAME = REPLACE(!p.NAME,'Copy-of-','')
endif
enddo
do !p values !!CE.MEMBERS
if (!p.TYPE eq 'EQUIPMENT') then
!p.NAME = REPLACE(!p.NAME,'Copy-of-','')
endif
enddo
```

说明：两个循环分别覆盖本机词库里设备类型的两种写法（EQUI / EQUIPMENT），只删除名字中的 `Copy-of-` 片段，不含该片段的设备名不受影响。若回读后仍有带 `Copy-of-` 的设备，说明它们不是当前 zone 的直接成员，需改用按层级收集的写法。


### 把当前 zone 下所有管道名字里的 Copy-of- 去掉，用一条循环命令一次改完

- 实测：k676 / 2026-09-23 00:32
- 类型：写操作（需 allow_write=true）

```pml
do !p values !!CE.MEMBERS
if (!p.TYPE eq 'PIPE') then
!p.NAME = REPLACE(!p.NAME,'Copy-of-','')
endif
enddo
```

当前 zone 直接成员里的管道类型是 `PIPE`，直接在循环里用 `REPLACE` 去掉名字中的 `Copy-of-`：

说明：不含 `Copy-of-` 的管道名不受影响；若结果里仍有带 `Copy-of-` 的管道，说明它们不是当前 zone 的直接成员（在子层级里），告我一声，我改用按层级收集的写法。


### 把当前 zone 下所有 pipe 名字里的 Copy-of- 去掉

- 实测：k677 / 2026-09-23 00:32
- 类型：写操作（需 allow_write=true）

```pml
do !p values !!CE.MEMBERS
if (!p.TYPE eq 'PIPE') then
!p.NAME = REPLACE(!p.NAME,'Copy-of-','')
endif
enddo
do !p values !!CE.MEMBERS
!n = !p.NAME
enddo
```

当前 zone 直接成员里的 PIPE，名字中带 `Copy-of-` 的去掉该片段：

说明：
- 只处理 `TYPE eq 'PIPE'` 的直接成员；名字里不含 `Copy-of-` 的不受影响。
- 第二个循环回读改名后的成员名（`!n` 为最后一个成员名），执行结果发我，我按需要给逐条列名的写法。
- 若仍有带 `Copy-of-` 的 pipe，说明它们不是当前 zone 的直接成员（在子层级里），告诉我，我改用按层级收集的写法。


### 把当前 zone 下所有 pipe 名字里的 Copy-of- 替换成空

- 实测：k679 / 2026-09-23 00:32
- 类型：写操作（需 allow_write=true）

```pml
do !p values !!CE.MEMBERS
if (!p.TYPE eq 'PIPE') then
!p.NAME = REPLACE(!p.NAME,'Copy-of-','')
endif
enddo
do !p values !!CE.MEMBERS
!n = !p.NAME
enddo
```

直接改名，只处理类型为 PIPE 的直接成员：

说明：
- `REPLACE(!p.NAME,'Copy-of-','')` 把名字里的 `Copy-of-` 片段删掉，不含该片段的 pipe 名不受影响。
- 末尾循环回读成员名（`!n` 回传最后一个成员名）。
- 若执行后仍有带 `Copy-of-` 的 pipe，说明它们不是当前 zone 的直接成员（在子层级里），告诉我，我改用 collect 收集整层的写法。



## 属性、等级与描述

关键词：属性 等级 描述 温度 用途 PSPEC ISPE TSPE DESC TEMP PURP 回读

### 把当前元素的描述设成 AABBCC，然后回读一遍确认。

- 实测：k935 / 2026-09-23 07:38
- 类型：写操作（需 allow_write=true）

```pml
!!CE.DESC = 'AABBCC'
!d = !!CE.DESC
```

第一条把当前元素的 Description 设为 `AABBCC`，第二条回读该属性值（`!d` 随结果一并回传），回显为 `AABBCC` 即设置成功。


### 把当前元素的温度设成 150 度，回读确认。

- 实测：k937 / 2026-09-23 07:38
- 类型：写操作（需 allow_write=true）

```pml
!!CE.TEMP = 150
!t = !!CE.TEMP
```

按词库温度属性 `TEMP`（Real）设置并回读：

回读 `!t` 应为 `150`。若报 `(2,201) Element ... does not have attribute TEMP`，说明当前元素词库没有 `TEMP`，把 `!t = !!CE.TYPE` 的结果发我，我按该词库换属性名再试。


### 把当前元素的用途设成 PIPI，回读确认。

- 实测：k703 / 2026-09-24 00:22
- 类型：写操作（需 allow_write=true）

```pml
!!CE.PURP = 'PIPI'
!u = !!CE.PURP
!t = !!CE.TYPE
```

把当前元素用途设为 PIPI，并回读：

`!u` 回显 `PIPI` 即设置成功；若报属性不可写或词库校验失败，把 `!t` 的类型值发我，改试对应词库属性。


### 给当前元素写描述，描述文字本身带一个单引号，比如 AA'BB，命令要怎么写才通过？

- 实测：k1011 / 2026-09-23 08:36
- 类型：写操作（需 allow_write=true）

```pml
DESC |AA'BB|
!d = !!CE.DESC
!!CE.DESC = |AA'BB|
!d = !!CE.DESC
```

描述里含单引号时不能再用单引号定界，改用竖线 `|…|` 包住整串：

第一行把当前元素的 Description 设为 `AA'BB`（竖线只是定界符，不会写进描述）；第二行回读，`!d` 回显 `AA'BB` 即成功。

若回读时竖线被算作内容，改用属性直接赋值：


### 把当前元素的等级（Pspec）指向工程里真实存在的 /A3B，并回读确认。

- 实测：k1013 / 2026-09-23 08:36
- 类型：写操作（需 allow_write=true）

```pml
PSPEC /A3B
!p = !!CE.PSPEC.NAME
```

第一条把当前元素的等级引用指向 `/A3B`；第二条回读该引用名，`!p` 回显 `/A3B` 即设置成功。若回显 `Nulref` 或报 `(41,12)` 一类错误，说明该等级名在当前工程里不存在或属性不可写，把 `!t = !!CE.TYPE` 的结果发我再判断。


### 把当前管道的 Pspec、Ispec、Tspec 三个等级都设成 /A3B，并分别回读。

- 实测：k923 / 2026-09-23 07:38
- 类型：写操作（需 allow_write=true）

```pml
PSPEC /A3B
ISPE /A3B
TSPE /A3B
!p = !!CE.PSPEC.NAME
!i = !!CE.ISPE.NAME
!s = !!CE.TSPE.NAME
```

三条设置命令把当前元素的 Pspec / Ispec / Tspec 都指向 `/A3B`；随后三个变量分别回读三个引用的名字，都回显 `/A3B` 即设置成功。若某个回显 `Nulref` 或报错，说明该等级名在当前工程里不存在或属性不可写，把 `!t = !!CE.TYPE` 的结果发我再判断。


### 把当前管道的 Pspec、Ispec、Tspec 都指向 /A3B，然后分别回读这三个等级。

- 实测：k1020 / 2026-09-23 08:36
- 类型：写操作（需 allow_write=true）

```pml
PSPEC /A3B
ISPE /A3B
TSPE /A3B
!p = !!CE.PSPEC.NAME
!i = !!CE.ISPE.NAME
!s = !!CE.TSPE.NAME
```

把当前元素的三个等级都指向 `/A3B`，随后逐个回读引用名：

三个变量都回显 `/A3B` 即设置成功；若某个回显 `Nulref` 或报 `(41,12)` 类错误，说明该等级名在当前工程里不存在或属性不可写，把 `!t = !!CE.TYPE` 的结果发我再判断。



## 导航、成员顺序与分支方向

关键词：导航 跳转 成员 顺序 重排 方向 分支 FORWARD BACKWARD REORDER Q MEM 锁定 解锁 去名

### 从分支 /100-B-1-B2 跳到它所属的管道（上一级），并报出名字。

- 实测：k1018 / 2026-09-23 08:36
- 类型：只读/会话状态

```pml
/100-B-1-B2
/100-B-1
!n = !!CE.NAME
!t = !!CE.TYPE
```

按命名规则，分支 `/100-B-1-B2` 的所属管道为 `/100-B-1`，直接跳过去再回读名字：

执行后 `!n` 是所属管道的名字，`!t` 是它的实际类型（本工程可能返回 PIPE / TUBING 等）。

若第二行报「名字不存在或名字不唯一」，说明管道不叫 `/100-B-1` 或同名元素有多处，请把该分支的完整层级路径告我，我换成 `/SITE/ZONE/100-B-1` 形式重跳。


### 跳到 zone /PIPES 里最后一条管道上，并报出它的名字。

- 实测：k1019 / 2026-09-23 08:36
- 类型：只读/会话状态

```pml
/PIPES
do !p values !!CE.MEMBERS
if (!p.TYPE eq 'PIPE') then
!lastref = !p
endif
enddo
!!CE = !lastref
!n = !!CE.NAME
!t = !!CE.TYPE
```

进入 zone 后遍历直接成员，把最后一条 PIPE 记下来再切过去，最后回读名字：

回读 `!n` 即该 zone 下最后一条管道的名字，`!t` 是它的实际类型；若 `!n` 显示为 `/PIPES`，说明该 zone 下没有 PIPE 成员（或 `/PIPES` 不是完整路径，把首行换成完整路径即可）。


### 把光标移到 zone /PIPES 下的第一条管道上，并报出它的名字。

- 实测：k1022 / 2026-09-23 08:36
- 类型：只读/会话状态

```pml
/PIPES
!i = 0
do !p values !!CE.MEMBERS
if (!p.TYPE eq 'PIPE') then
!i = !i + 1
if (!i eq 1) then
!firstref = !p
endif
endif
enddo
!!CE = !firstref
!cn = !!CE.NAME
!ct = !!CE.TYPE
```

回读：`!cn` 是该 zone 下第一条管道的名字，`!ct` 是它的实际类型。若 `!cn` 显示的是 `/PIPES`（zone 本身），说明该 zone 下没有 PIPE 成员；若 `/PIPES` 不是完整路径，首行换成完整路径即可。


### 光标在 /100-B-1 的第二条分支上，退回前一条分支，并报出名字。

- 实测：k704 / 2026-09-24 10:39
- 类型：只读/会话状态

```pml
/100-B-1
!cnt = 0
do !p values !!CE.MEMBERS
!cnt = !cnt + 1
if (!cnt eq 1) then
!prevref = !p
endif
enddo
!!CE = !prevref
!n = !!CE.NAME
!t = !!CE.TYPE
```

说明：进入管道 `/100-B-1`，遍历其成员取第 1 条（即第二条分支的前一条），把光标落回它上面，`!n` 就是前一条分支的名字、`!t` 是它的实际类型。若首行报名字不唯一，把首行换成完整路径（如 `/SITE/ZONE/100-B-1`）再执行。


### 光标在 /100-B-1 的第一条分支上，往后跳到第二条分支，并报出名字。

- 实测：k1017 / 2026-09-23 08:36
- 类型：只读/会话状态

```pml
/100-B-1
!cnt = 0
do !p values !!CE.MEMBERS
!cnt = !cnt + 1
if (!cnt eq 2) then
!nextref = !p
endif
enddo
!!CE = !nextref
!n = !!CE.NAME
!t = !!CE.TYPE
```

按分支在管道下的排列顺序取第 2 条，把光标落到它上面并回读名字：

执行后 `!n` 是第二条分支的名字，`!t` 是它的实际类型（BRANCH / TUBING 等按本工程词库返回）。若首行 `/100-B-1` 报名字不唯一，把它换成完整路径 `/SITE/ZONE/100-B-1` 再跑一次。


### 把当前 zone 的第 3 个成员排到第 1 个成员前面（必须站在 Owner 层操作），回读成员顺序。

- 实测：k955 / 2026-09-23 07:38
- 类型：写操作（需 allow_write=true）

```pml
!t = !!CE.TYPE
REORDER 3 BEFORE 1
!s = ''
!i = 0
do !p values !!CE.MEMBERS
!i = !i + 1
!s = !s & STRING(!i) & ':' & !p.NAME & ' | '
enddo
```

- `REORDER 3 BEFORE 1` 在 Owner 层（当前 zone）执行，把第 3 个成员排到第 1 个前面；若 CE 不在 zone 上，先输入该 zone 的路径名跳过去执行。
- `!t` 确认当前 CE 类型，`!s` 回读重排后的成员顺序（`序号:名字`）。


### 把当前 zone 的第 3 个成员排到第 1 个成员后面（必须站在 Owner 层操作），回读成员顺序。

- 实测：k1030 / 2026-09-23 08:36
- 类型：写操作（需 allow_write=true）

```pml
!t = !!CE.TYPE
REORDER 3 AFTER 1
!s = ''
!i = 0
do !p values !!CE.MEMBERS
!i = !i + 1
!s = !s & STRING(!i) & ':' & !p.NAME & ' | '
enddo
```

在 Owner 层（当前 zone）执行重排，并回读成员顺序：

说明：
- `REORDER 3 AFTER 1` 必须在成员的 Owner（即当前 zone）层执行；若光标停在某个成员（管/设备）上，先输入该 zone 的路径名跳过去再执行。
- `!t` 回读当前 CE 类型，应为 `ZONE`，否则命令会报错。
- `!s` 是重排后的成员清单（`序号:名字`），原第 3 个成员应出现在第 1 个之后。


### 把当前分支的方向切成正向，回读分支成员清单的排列方向。

- 实测：k1313 / 2026-09-24 00:36
- 类型：写操作（需 allow_write=true）

```pml
FORWARD
Q MEM
```

- `FORWARD` 把当前分支切成正向；方向回读看 `Q MEM` 的表头：正向是 `Members`，反向是 `Mback`。
- 不要拿 `do !p values !!CE.MEMBERS` 的循环顺序当方向判据：本机实测循环顺序不随 `FORWARD/BACKWARD` 改变。


### 把当前分支的方向切成反向，回读分支成员清单的排列方向。

- 实测：k1314 / 2026-09-24 00:36
- 类型：写操作（需 allow_write=true）

```pml
BACKWARD
Q MEM
```

- `BACKWARD` 把当前分支切成反向；方向回读看 `Q MEM` 的表头：反向是 `Mback`。
- 不要拿成员循环顺序当方向判据（本机实测不随方向变化）。


### 查当前元素是否被锁定，然后锁定它、再解锁，每一步都回读。

- 实测：k1008 / 2026-09-23 08:36
- 类型：写操作（需 allow_write=true）

```pml
!a = !!CE.LOCK
LOCK CE
!b = !!CE.LOCK
UNLOCK CE
!c = !!CE.LOCK
```

- `!a`：操作前锁定状态，未锁应为 `FALSE`
- `LOCK CE` 后 `!b` 应为 `TRUE`
- `UNLOCK CE` 后 `!c` 应回到 `FALSE`


### 一次解锁本会话里所有被锁住的元素。

- 实测：k930 / 2026-09-24 00:22
- 类型：写操作（需 allow_write=true）

```pml
UNLOCK ALL
!a = !!CE.LOCK
```

`UNLOCK ALL` 一次性解锁本会话中所有被锁住的元素；`!a` 回读当前元素锁定状态（应为 `FALSE`）。


### 去掉当前元素的名字，然后回读看它的名字变成什么。

- 实测：k1010 / 2026-09-23 08:36
- 类型：写操作（需 allow_write=true）

```pml
UNNAME
!n = !!CE.NAME
```

`UNNAME` 去掉当前元素的名字；`!n` 回读名字确认（通常回传空串，或提示该属性不可用，即已无名）。



## 定位、移动、朝向与出入口

关键词：定位 移动 平移 坐标 朝向 方向 出入口 MOVE POS AT DIST THR ROTATE ARRIVE LEAVE FLIP PIN

### 把当前元件精确定位到 X20 Y30，回读坐标。

- 实测：k734 / 2026-09-24 00:23
- 类型：写操作（需 allow_write=true）

```pml
AT X 20 Y 30
!p = STRING(!!CE.POS)
```

按 X=20、Y=30 精确定位当前元件，并回读坐标：

`!p` 应为 `E 20 N 30 U <原高程>`（Z 轴不变）。若 `AT` 报语法错，告诉我 `!t = !!CE.TYPE` 的结果，改用 `POS E 20 N 30 U <当前U值>` 重设。


### 把当前元件精确定位到 E1000 U2000，回读坐标。

- 实测：k735 / 2026-09-24 00:23
- 类型：写操作（需 allow_write=true）

```pml
POS E 1000 N 0 U 2000
!p = STRING(!!CE.POS)
!e = !!CE.EAST
!n = !!CE.NORTH
!u = !!CE.UP
```

`POS` 把当前元件定位到 E=1000、N=0、U=2000；随后三条回读实际坐标，`!p` 应为 `E 1000 N 0 U 2000`。

若第一条报错（元件位置受限、需先定支管 P 点或该词库不支持直接改 POS），把 `!t = !!CE.TYPE` 的回显给我，我改用对应方式处理。


### 把当前元件沿 X20 Y30 相对平移，回读坐标。

- 实测：k1033 / 2026-09-23 08:36
- 类型：写操作（需 allow_write=true）

```pml
MOVE BY X 20 Y 30
!p = STRING(!!CE.POS)
```

`MOVE BY` 做相对平移：X（东）+20、Y（北）+30，单位 mm，Z 不变；随后 `!p` 回读平移后的位置串（形如 `E 20 N 30 U 0`），用来核对结果。


### 把当前元件沿 E 方向相对平移 1000，回读坐标。

- 实测：k1032 / 2026-09-23 08:36
- 类型：写操作（需 allow_write=true）

```pml
MOVE BY E 1000
!p = STRING(!!CE.POS)
```

说明：`MOVE BY E 1000` 把当前元件沿 E（东）向相对平移 1000 mm；`!p` 回读新坐标串（E 值应比平移前大 1000，N、U 不变）。若该元件定位受支管/支座约束而报错，把 `!t = !!CE.TYPE` 的结果给我，我改用该类型的定位属性处理。


### 沿出口方向把元件定位点前移 1000，回读坐标。

- 实测：k1154 / 2026-09-24 00:22
- 类型：写操作（需 allow_write=true）

```pml
DIST 1000
!p = STRING(!!CE.POS)
```

沿当前元件出口方向（轴线）把定位点前移 1000，然后回读坐标：

- `DIST 1000`：不带参照物，定位点沿当前元件轴线（即出口方向）前移 1000 mm。
- `!p` 回读定位点坐标串，用于核对。


### 设一个辅助定位点 Pin1 在 U1000，用它做一次定位，最后关掉这个辅助点。

- 实测：k1004 / 2026-09-23 08:36
- 类型：写操作（需 allow_write=true）

```pml
PIN1 BY U 1000
DIST 0 THR PIN1
PIN1 OFF
```

设 Pin1 沿 Up 方向到 1000，用它把当前元素定位过去，最后关闭该辅助点：

说明：
- `PIN1 BY U 1000`：PIN1 沿 Up 方向移动 1000（若 PIN1 有残留位置，先 `PIN1 BY U 0` 复位再执行）。
- `DIST 0 THR PIN1`：当前元素定位点沿其轴向对齐到 PIN1（距离 0，即落在辅助点上）。
- `PIN1 OFF`：关闭辅助定位点。

若第二行报错（CE 不在元件层级，或 THR 不接受 PIN 参照），回传结果后改用支管头定位 `POS PT THR PIN1` 重给。


### 把定位点沿前一个元件出口方向对齐到 U3000 高度，回读坐标。

- 实测：k999 / 2026-09-24 00:22
- 类型：写操作（需 allow_write=true）

```pml
THR U 3000
!p = STRING(!!CE.POS)
!u = !!CE.UP
THR E 0 N 0 U 3000
!p = STRING(!!CE.POS)
!u = !!CE.UP
```

沿当前元件轴线（即前一个元件出口方向）把定位点对齐到 U3000 高程，然后回读坐标与高程：

- `THR U 3000`：定位点沿轴线方向穿透到高程 U3000 处，即"前元件出口方向 + U3000"的交点。
- `!p` 回读定位点坐标串，`!u` 回读高程（应等于 3000）。

若第一条报语法错（本机对不全的坐标参照不接受），改用完整参照点：


### 定位点与下一个元件的中心定位，距离 1000，回读坐标。

- 实测：k1095 / 2026-09-23 12:48
- 类型：写操作（需 allow_write=true）

```pml
DIST 1000 TO NEXT
!p = STRING(!!CE.POS)
```

- 与下一个元件中心定位 1000；`TO NEXT` 是实测写法。
- 另一种写法 `DIST 1000 THR NEX` 也可用；优先用 `TO NEXT`。


### 把当前元件的入口点定位到距前一个元件出口点 100 的位置，回读坐标。

- 实测：k1144 / 2026-09-23 14:32
- 类型：写操作（需 allow_write=true）

```pml
DIST 100 THR PREV
!p = STRING(!!CE.POS)
!u = !!CE.UP
```

把当前元件的定位点沿轴线穿透到前一个元件，停在距其出口点 100 的位置，并回读坐标与高程：

- `DIST 100 THR PREV`：沿元件轴线定位到前一个元件出口点外侧 100 处。
- `!p` / `!u` 回读实际坐标与高程，用于核对。

若第一条报语法错（本机对 `THR PREV` 参照不接受），把 `!p` 的回显给我，改用显式参照 `DIST 100 TO PREV` 重给。


### 把当前弯头的出口方向改成东向，回读方位和角度。

- 实测：k1083 / 2026-09-23 12:25
- 类型：写操作（需 allow_write=true）

```pml
DIR E
!a = !!CE.ANGLE
!o = STRING(!!CE.ORI)
```

把当前弯头出口改为东向，并回读角度与方位：

说明：`DIR E` 把当前弯头出口方向改为东向（同时会改动 Angle 属性，本机可能带一条 `(61,88) SPREF not found or unset` 警告，属正常）；`!a` 回读角度，`!o` 回读方位串。若 `ORI` 报属性名无效，把报错原文发我，我换本机词库里的方位属性重读。


### 让当前元件沿轴线反向旋转 90 度，回读方位。

- 实测：k1312 / 2026-09-24 00:35
- 类型：写操作（需 allow_write=true）

```pml
ROTATE BY -90
!o = STRING(!!CE.ORI)
!a = !!CE.ANGLE
```

沿轴线反向旋转 90 度（负角＝反向），回读方位：

- `ROTATE BY -90`：绕当前元件自身轴线反向转 90°。
- `!o` / `!a` 回读方位串与角度值。若该元件被支管/连接约束住而报 `(61,x)`，把回显给我，改从支管 P 点方向处理。


### 把当前元件的 Arrive/Leave 出入口点互换，回读 Arrive/Leave。

- 实测：k997 / 2026-09-23 08:34
- 类型：写操作（需 allow_write=true）

```pml
FLIP
!a = !!CE.ARRIVE
!l = !!CE.LEAVE
```

`FLIP` 把当前元件的 Arrive 与 Leave 出入口点互换；后两条回读互换后的 `ARRIVE` / `LEAVE` 值。若回显报属性名无效（词库变体），把 `!t = !!CE.TYPE` 的结果发我，换用该词库对应的点位属性名重写。


### 把当前元件的出入口点改成入口 1、出口 3，回读 Arrive/Leave。

- 实测：k919 / 2026-09-23 07:38
- 类型：写操作（需 allow_write=true）

```pml
ARRIVE 1
LEAVE 3
!a = !!CE.ARRIVE
!l = !!CE.LEAVE
```

前两条把当前元件的入口点设为 1、出口点设为 3；后两条回读 `ARRIVE` / `LEAVE`，应为 `1` 和 `3`。若报属性或词库不支持，把 `!t = !!CE.TYPE` 的结果发我，改用该词库对应的属性名（如 `ARR`/`LEAV`）重写。



## 连接与拷贝

关键词：连接 拷贝 复制 分支 管口 CONN COPY 成员 改名

### 把当前分支的头连到设备 /D1201 的管口 /D1201-N1，回读分支头的连接参照。

- 实测：k853 / 2026-09-24 00:22
- 类型：写操作（需 allow_write=true）

```pml
CONN PH TO /D1201-N1
!h = !!CE.HREF
!n = !!CE.NAME
```

把当前分支的头连到设备 /D1201 的管口 /D1201-N1，并回读头连接参照：

- `!h` 应回读为管口 `/D1201-N1`；`!n` 核对当前 CE 确实停在要操作的那条分支上。
- 若本机词库把分支头的连接参照存成别的属性名（会报 attribute 无效），把报错原文发我，我换对应属性名重读。


### 把当前分支的尾连到阀门 /V105 的第 4 点，回读分支尾的连接参照。

- 实测：k863 / 2026-09-24 00:22
- 类型：写操作（需 allow_write=true）

```pml
CONN PT TO P4 OF /V105
!t = !!CE.TREF
!n = !!CE.NAME
```

把当前分支尾连到阀门 /V105 的 P4，并回读尾部连接参照：

- `CONN PT TO P4 OF /V105`：分支尾点到阀门第 4 点。
- `!t` 回读尾部连接参照，应为 `/V105` 的 P4；`!n` 核对当前分支名。

若 `TREF` 报 attribute 无效，把报错原文发我，我换本机实际的尾部参照属性名重读。


### 把当前分支的头连到另一条分支 /100-B-1-B2 的尾，回读分支头的连接参照。

- 实测：k865 / 2026-09-24 00:22
- 类型：写操作（需 allow_write=true）

```pml
CONN PH TO /100-B-1-B2
!h = !!CE.HREF
!n = !!CE.NAME
```

`CONN PH TO /100-B-1-B2`：把当前分支的头（PH）接到目标分支 /100-B-1-B2 的开口端（未指定端头时取就近开口端，一般即尾端）。
`!h`：回读分支头的连接参照，应指向 `/100-B-1-B2`；`!n`：确认 CE 仍在当前分支上。

若回连到了目标分支的头而不是尾，或 `HREF` 报属性无效，把回读值/报错原文发我，我再换属性名或改用 `CONN PH TO PT OF /100-B-1-B2`。


### 把当前分支的头连到设备 /D1201 的管口 /D1201-N5，回读分支头的连接参照。

- 实测：k866 / 2026-09-24 00:22
- 类型：写操作（需 allow_write=true）

```pml
CONN PH TO /D1201-N5
!h = !!CE.HREF
!n = !!CE.NAME
```

把当前分支的头连到设备管口 /D1201-N5，并回读分支头的连接参照：

- `CONN PH TO /D1201-N5`：把当前分支头（PH）连到管口 /D1201-N5。
- `!h = !!CE.HREF`：回读分支头的连接参照，应指向 `/D1201-N5`；若本机词库把头连接参照存成别的属性名（报 attribute 无效），把报错原文发我，我换属性名重读。
- `!n = !!CE.NAME`：核对 CE 确实停在目标分支上。


### 拷贝 /W2-P1 并把它重命名成 /PIPE2，回读拷贝的成员。

- 实测：k1168 / 2026-09-23 23:18
- 类型：写操作（需 allow_write=true）

```pml
COPY /W2-P1 REN /W2-P1 /PIPE2
!n = !!CE.NAME
!c = 0
!s = ''
do !p values !!CE.MEMBERS
!c = !c + 1
!s = !s & !p.TYPE & ' ' & !p.NAME & ' | '
enddo
```

拷贝并重命名为 /PIPE2，随后回读副本名字、成员数量与成员清单：

- `COPY /W2-P1 REN /W2-P1 /PIPE2`：拷贝 /W2-P1（成员一并拷贝）并把副本改名为 /PIPE2，副本成为当前元素。
- `!n`：应回读为 `/PIPE2`。
- `!c`：副本直接成员数量；`!s` 为成员清单（`类型 名字 |` 依次拼接）。

若 `!n` 不是 `/PIPE2` 或 `!c` 为 0，把 [EXEC-RESULT] 发我，我改用先定位父层级再 `RENAME /PIPE2` 的写法。


### 把 /W2-P1 的数据连同它的成员一起拷到当前管道上，回读描述、等级和成员清单。

- 实测：k1103 / 2026-09-23 14:02
- 类型：写操作（需 allow_write=true）

```pml
COPY /W2-P1
!n = !!CE.NAME
!d = !!CE.DESC
!ps = !!CE.PSPEC
!c = 0
!s = ''
do !p values !!CE.MEMBERS
!c = !c + 1
!s = !s & !p.TYPE & ' ' & !p.NAME & ' | '
enddo
```

把 /W2-P1 的数据（连同成员）拷到当前管道，再回读描述、等级和成员清单：

- `COPY /W2-P1`：以 /W2-P1 的数据覆盖当前管道（成员一并拷贝），CE 不变。
- `!n` 当前元素名，`!d` 描述，`!ps` 等级（PSPEC），`!c` 成员数量，`!s` 成员清单（`类型 名字 |` 依次拼接）。

若 `!c` 为 0 或 `!s` 为空，说明当前 CE 不接受成员，把回传结果发我，我改用先定位父层级的写法。


### 把 /W2-P1 的所有成员拷到当前元素下面，回读成员清单。

- 实测：k1165 / 2026-09-23 23:17
- 类型：写操作（需 allow_write=true）

```pml
COPY MEM OF /W2-P1
!n = !!CE.NAME
!c = 0
!s = ''
do !p values !!CE.MEMBERS
!c = !c + 1
!s = !s & !p.TYPE & ' ' & !p.NAME & ' | '
enddo
```

把 /W2-P1 的全部成员拷到当前元素（CE）下，并回读成员清单：

- `COPY MEM OF /W2-P1`：把 /W2-P1 的全部成员拷贝到当前元素下面。
- `!n` 回读当前元素名（确认拷贝落点），`!c` 拷贝后直接成员数量，`!s` 成员清单（`类型 名字 |` 依次拼接）。

若回读 `!c` 为 0 或 `!s` 为空，把 [EXEC-RESULT] 发我，我改成先定位到 /W2-P1 的上层再逐条拷贝的写法。


### 拷贝命名的成员必须组合 Rename：把 /100-B-8-B1 的第 4 到第 10 个成员拷到当前 branch 并把旧名里的 /100-B-8-B1 改成 /CAEA200。

- 实测：k1166 / 2026-09-23 23:18
- 类型：写操作（需 allow_write=true）

```pml
COPY MEM 4 TO 10 OF /100-B-8-B1 REN /100-B-8-B1 /CAEA200
!n = !!CE.NAME
!t = !!CE.TYPE
!c = 0
!s = ''
do !p values !!CE.MEMBERS
!c = !c + 1
!s = !s & !p.TYPE & ' ' & !p.NAME & ' | '
enddo
```

一条 `COPY … REN` 完成拷贝+改名，然后回读落点成员确认：

- `COPY MEM 4 TO 10 OF /100-B-8-B1 REN /100-B-8-B1 /CAEA200`：取源管道第 4–10 个直接成员拷到当前 branch，拷贝时把名字里的 `/100-B-8-B1` 换成 `/CAEA200`。
- `!n` / `!t`：确认拷进的落点就是当前 branch。
- `!c` / `!s`：成员数量与清单（`类型 名字 |`），名字应已全部是 `/CAEA200/…`。

若 `!s` 里仍是旧前缀或数量不对，把 [EXEC-RESULT] 发我。


### 把前一条 branch 的第 4 到第 10 个元件拷到当前 branch，回读成员数。

- 实测：k1371 / 2026-09-24 10:39
- 类型：写操作（需 allow_write=true）

```pml
COPY MEM 4 TO 10 OF /100-B-8-B1
!n = !!CE.NAME
!t = !!CE.TYPE
!c = 0
!s = ''
do !p values !!CE.MEMBERS
!c = !c + 1
!s = !s & !p.TYPE & ' ' & !p.NAME & ' | '
enddo
```

把前一条 branch（/100-B-8-B1）的第 4–10 个元件拷到当前 branch，并回读成员数与清单：

- `COPY MEM 4 TO 10 OF /100-B-8-B1`：只拷源 branch 的第 4–10 个直接成员到当前 branch（不带 `REN`，保留原名）。
- `!n` / `!t` 确认落点是当前 branch；`!c` 即当前 branch 的成员总数；`!s` 为成员清单。

若源 branch 不是 `/100-B-8-B1`，或 `!c` 与预期不符（例如报 `(41,12) Name … already used`），把 [EXEC-RESULT] 发我，我改用带 `REN /旧 /新` 的写法。


### 收尾到分支里最后一个元件：把分支尾连到它上面（前提是最后一个元件已定位定向）。

- 实测：k1171 / 2026-09-24 00:22
- 类型：写操作（需 allow_write=true）

```pml
!m = ''
do !p values !!CE.MEMBERS
!m = !p.NAME
enddo
CONN PT TO $!m
!t = !!CE.TREF
```

把分支尾连到最后一个成员上，并回读尾部连接参照：

- 循环末次迭代把分支最后一个成员的路径名留在 `!m`；
- `CONN PT TO $!m` 把当前分支尾点连到该元件（前提：它已定位定向，否则报 `(7,23)`）；
- `!t` 回读尾部连接参照，确认已挂到最后一个元件上。

若 `!t` 报属性无效，把报错原文发我，我换本机实际的尾部参照属性名重读。



## 文件输出与其他

关键词：文件 输出 日志 FILE ALPHA LOG 记录 回显

### 把当前元素输出到文件 D:/AVEVA/Plant/PDMS12.1.SP4/PDCopilot/train/ce-out.txt，输出完关掉文件。

- 实测：k810 / 2026-09-24 00:23
- 类型：写操作（需 allow_write=true）
- 注意：示例把文件写到 PDMS 安装目录；执行前先确认目录存在且可写，建议改成你自己的临时目录。

```pml
FILE /D:/AVEVA/Plant/PDMS12.1.SP4/PDCopilot/train/ce-out.txt
OUTPUT CE
FILE END
```


### 把命令行的回显记录到文件 D:/AVEVA/Plant/PDMS12.1.SP4/PDCopilot/train/devcmd.log，记录完关掉。

- 实测：k811 / 2026-09-24 00:23
- 类型：写操作（需 allow_write=true）
- 注意：示例把文件写到 PDMS 安装目录；执行前先确认目录存在且可写，建议改成你自己的临时目录。

```pml
ALPHA LOG /D:/AVEVA/Plant/PDMS12.1.SP4/PDCopilot/train/devcmd.log
!pdcx = 1
ALPHA LOG END
```

第一行开始把命令行回显记入该文件，中间的执行内容都会写进去（这里插一条赋值语句作为可见的记录内容），第三行 `ALPHA LOG END` 关闭记录。

