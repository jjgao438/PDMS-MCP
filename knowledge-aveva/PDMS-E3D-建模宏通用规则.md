# 建模宏通用规则（用 .mac 按图纸批量建模型 + CAD 取数 + 静态校验）

> **本文是"宏建模型"这条轨道的唯一规则页**（2026-10-21 新增，源于 PKPM2PDMS 围墙专项
> 645 柱 / 593 跨 / 19,485 构件、18 版返工的实证）。
> 适用：写 `.mac` 在 PDMS 12.1 SP4 里建 SITE/ZONE/STRU/SUBS 及 BOX / PYRAM / EXTRU / NBOX；
> 以及从 DWG→DXF 取平面定位与立面轮廓、生成宏、过静态校验。
> 不适用：PML 表单/对象/函数开发（见 [PML生成规范](PML生成规范的冲突文件%202026-09-08%2020：34：14.859610.md) 与 [PML审核规范](PML审核规范.md)）。
> **所有结论都带本机官方源码 / DMRM 出处，不是推测**；出处路径均相对
> `D:\AVEVA\Plant\PDMS12.1.SP4\`。

---

## 一、层级：父子由 `END` 决定，不是名字里的斜杠

**最常见的致命误解**：以为 `NEW STRU /A/B/C` 是在 `/A/B` 下建 `C`。

事实：`NEW <类型> /A/B/C` 里整串斜杠**只是元素名字**，父级永远是**当前元素（CE）**；
层级完全靠 `END` 控制——`END` 结束当前元素并把 CE 弹回上级。

官方同构写法（PDMS 自己导出的宏）：`PMLLIB\...\MsrGrating.pmlfrm:1098~5730`，
通篇 `NEW <类型> … END` 逐层嵌套。

```pml
ZONE
NEW STRU $!zoneName/FOOTING
  NEW SUBSTRUCTURE $!zoneName/FOOTING/1
    NEW PYRAM
      POS E … N … U …
      XBOTTOM 1516  YBOTTOM 1516  XTOP 1170  YTOP 1170  HEIGHT 300
    END
  END
END
```

**反例（实际踩过）**：1,883 个 SUBS 全写成 `NEW SUBSTRUCTURE /WALL_围墙/FOOTING/DJj01_1`
而中间不 `END`，结果全挂到同一个 STRU 下，树里只剩一层。

**整宏体检第一式**：`END 数 == Σ(各类元素数)`。元素包括 ZONE/STRU/SUBS/BOX/PYRAM/EXTRU/NBOX/LOOP/VERT，
每个各占一个 `END`；差 1 就说明有元素没闭合或多了 `END`。

## 二、裸层级导航命令（把 CE 收敛回上级）

单独一行的 `SITE` / `ZONE` / `STRU` / `FRMW` / `SUBS` 是**导航命令**：把 CE 收敛到最近的该类祖先。

- `PMLLIB\design\forms\fratemplatecopy.pmlfrm:36-69`：`last stru` → `new stru $!<zn>/N` → 又发一条裸 `stru`
- 插件 `engine/macgen.py:1102`：建 ZONE 前先发裸 `SITE`

用法：不要推理"上一段 END 之后 CE 停在哪"，先发一条裸层级命令归位再建。
稳妥做法是**每个 STRU 之前都发一条裸 `ZONE`**。

## 三、定位与朝向语义（每类都不同，必须逐项记）

| 类型 | 定位属性 | 语义 | 证据 |
|---|---|---|---|
| `BOX` | `POSITION E.. N.. U..` | **几何中心** | `PMLLIB\...\wall315.mac:3230` |
| `PYRAM` | `POS` | **高度中点** | `manfondasi.pmlfrm:184`（`!H1 = 0.5*Z + Z1 + 0.5*HE`）、`manyendrainage.pmlfrm:160` |
| `EXTRU` | `POS` | **拉伸起点面（单向）** | `PMLLIB\design\functions\extrusionsurface.pmlfnc:37-75` |
| `NBOX` | `POS` + `ORI` | **相对父 BOX** 的局部坐标 | `PMLLIB\...\msrpene.pmlfrm:65-76`、`msrhole.pmlfrm:66-70` |
| `VERT`（LOOP 内） | `POS E.. N.. U 0` | 相对 EXTRU 原点的**局部** X/Y | 官方 LOOP 写法 |

### 3.1 `EXTRU` 单向拉伸（最隐蔽的一条）

`extrusionsurface.pmlfnc:37-75`：

```
!returnVector.position  = !extrusion.pos.wrt(!extrusion)      -- 面从 pos 起
!returnVector.direction = !extrusion.ori.zDir()
!thickness              = !extrusion.height
if(top) !returnVector.position.up = !returnVector.position.up + !thickness
```

实体从 `pos` 沿 `zDir` **单向**长出 `height`，两侧不对称。
要**居中**于某轴线，`POS` 必须反向退 `height/2`：

```
局部 Z（拉伸方向）= (-uy, ux, 0)
POS = (cx, cy, z0) − (height/2)·(-uy, ux, 0) = (cx + h/2·uy, cy − h/2·ux, z0)
```

**反例**：矛头 `POS` 直接填竖杆中心 → 实体整体偏出 12.5（半个杆宽），侧面看像贴在一侧。
**校验法**：量「EXTRU 的 POS 到目标轴线的距离」，应等于 `height/2`。

### 3.2 拉伸体的两种姿势（认错视图就会全错）

`EXTRU` 永远沿**自己的局部 Z** 拉伸，截面画在**局部 X-Y 平面**：

| 姿势 | 局部 Y | 局部 Z | 截面画什么 | 用途 |
|---|---|---|---|---|
| 水平截面 + 竖直拉伸 | U / 法向 | 竖向 | 平面轮廓 | 柱、异形平面 |
| **竖直截面 + 水平拉伸** | **U（高度）** | **墙法向** | **立面轮廓** | 矛头、山花、立面造型 |

第二种的 `ORI` 必须同时给 Y 和 Z：

```
ORI Y IS E 0.000 N 0.000 U 1.000 AND Z IS E -1.0000 N 0.000 U 0.000
HEIGHT 25          ← 沿墙法向水平拉伸量
```

**判据**：图纸给立面形状（宽随高度变）就用竖直截面；给平面形状就用水平截面。

## 四、负体（NBOX 等）只能挂在被挖的那个实体下

- `SUBS` 的 Legal Members **不含**负体 → `NBOX` 直接挂 SUBS 是非法结构（DMRM5.05.467）。
- `BOX` / `EXTRUSION` 的 Legal Members **才是**负体表（DMRM5.05.363~366）。
- "在墙上开一个贯穿洞" = **砖芯 BOX + 两侧面层 BOX 各挂一个 NBOX**，三个负体拼起来才是通洞。
- `NBOX` 的 `POS`/`ORI` **相对父 BOX**：只给局部 Z 偏移 + 显式 `ORI Y IS N AND Z IS U`，
  不要填绝对坐标（官方 `msrpene.pmlfrm` 建完 `new box` 直接 `new nbox`，不给 POS/ORI）。

## 五、朝向写法：只认 `ORI Y IS … AND Z IS …`

- `ORI Y IS E .. N .. U .. AND Z IS <罗盘或矢量>`：官方 7,814 个 PML 文件里 **594 处**，主流写法。
- `ORIEN Z IS … AND Y IS …`：**0 处**。不要用。
- 只写 `ORI Y IS …` 时 Z 取缺省；**显式写全**，不依赖缺省（与知识库"显式设置"裁决一致）。
- `Z IS` 可以是罗盘（`U`/`N`）也可以是矢量（`E -1.0000 N 0.000 U 0.000`），后者用于"拉伸方向不朝上"。

## 六、命名：逐级继承，最底层构件不命名

插件 `engine/macgen.py:1093-1198` 的规则：

```
ZONE = <SITE名>_<文件名>
STRU = /<ZONE>/<专业>
SUBS = /<ZONE>/<专业>/<序号>        ← 末段只留序号
构件  = 不命名（交给 PDMS 自动编号）
```

**SITE 名不要写死**，宏开头先取当前 SITE 的名字再逐级派生：

```pml
SITE
!siteName = !!CE.NAME
!siteName = REPLACE(!siteName,'/','')
!zoneName = '/' & !siteName & '_围墙'
NEW ZONE $!zoneName
```

依据：`!x = '/' & !y` 见 `SetDrawingName.pmlfnc:43`、`admchkstampname.pmlfnc:50`；
`$!var/后缀` 见 `Mdsaddall.pmlfnc:69`（`ADD /$!NAME/DATUM`）、`mdsaddpad.pmlfnc:254`。

**构件命名会带来重名**：`SPEAR_01…19` 在每个跨里重复，1,300 个跨就是 1,300 个同名元素。
要么完全不命名，要么名字带**全局唯一**编号（本项目只给接线盒、灯箱三级命名，用柱序号 1~645）。

## 七、图纸取数（DWG → DXF → 数值证据）

### 7.1 先做实体普查，不要一上来找某个构件

```python
for e in msp:
    t = e.dxftype()   # LINE / LWPOLYLINE / POLYLINE / SPLINE / MTEXT / INSERT / HATCH …
```

同一构件常被拆成**多段曲线 + 多段直线**（一个矛头 = 6 段 SPLINE + 2 条边线）。
取点：`LWPOLYLINE.get_points('xy')`、`SPLINE.control_points`、`POLYLINE.vertices`、`LINE.start/end`。

### 7.2 窗口筛选必须排除大实体

```python
if max(xs) - min(xs) > 600 or max(ys) - min(ys) > 600:
    continue        # 排除图框/填充/整墙线
```

### 7.3 `SPLINE` 的 control_points **不在曲线上**

必须展平，否则轮廓量歪（本项目曾把 45.32 量成 42.77）：

```python
pts = [(p.x, p.y) for p in e.flattening(0.02)]     # 0.02 mm 弦高容差
```

再把展平点按 1 mm 分桶、取该高度处最大半宽，得到折线表。

### 7.4 基准标高要显式量出来

图纸里 ±0.00 未必在 y=0（本项目立面图 ±0.00 在 `y = 2590.8`）：`相对标高 = y − 2590.8`。
**先在图上找到 ±0.00 标注线或已知标高构件**，再写常数。

### 7.5 一个数值要有多个样本印证

同一构件在图里出现几十次时，量 3~5 个（本项目量了 21 个矛头），一致才写进尺寸表；
不一致说明存在多种规格，要分开建模。

### 7.6 视图判读纪律（两次返工的根源）

- **判平面还是立面**：看它和什么相接——立面轮廓的底边通常正好落在下方构件的顶边。
- **端面由相接关系定，不是由极值定**：本项目曾把轮廓**最宽处**当底面，做成"悬在杆顶的一块板"；
  实际底面 = 竖杆两条边线（坐标差 25.001），最宽处在腰部。
  **判据**：端面坐标与相邻构件边线坐标能对上（差 < 0.1）。
- **视图认错要回图纸重量**，不要在旧数据上局部修补。

## 八、生成器设计（脚本是唯一真源）

```
常量区（数字，每行注明出处章节）
   ↓
M 类（写行 + 计数的薄封装：zone/stru/subs/box/pyram/extru/nbox）
   ↓
main()（按段循环：基础 / 柱身 / 实体墙 / 栏杆段 …）
```

必须在**生成阶段**断言的不变量：

```python
assert abs(SPEAR_LO - bar_top) < 1e-6, '矛头底面必须与杆顶面重合'
assert abs(nix * wux + niy * wuy) < 1e-6, '内侧方向必须垂直于墙走向'
```

**凡是"两个构件必须刚好接上"的关系都写成断言**，不要靠改正数；断言失败比生成一份"看起来对"的宏有价值。

生成完打印各类元素计数 + 业务计数（跨数、开洞跨数），与校验器**独立算出的期望值**比。

## 九、静态校验链（八件套，缺一不可）

| 脚本 | 职责 | 判据举例 |
|---|---|---|
| 尺寸表逐行核对 | 数值 | 每层宽×高×标高、开洞尺寸、轮廓总宽/总高、拉伸量 |
| 语法白名单 | 语法 | 命令词都在官方源码见过；`ORI` 形式合法；`VERT` 数 = `FRADIUS` 数 |
| 交付验收 | 结构与数量 | 层级/命名/重名/每跨构件数/关键尺寸逐个出现/无零负尺寸 |
| 总账与编码 | 一致性 | `END` = 元素和；无 BOM；GBK 可解；CRLF |
| 建树语义 | 层级 | 模拟 `NEW`/`END` 建栈：栈平衡、父子类型配对、无重名 |
| 相接性 | 几何 | 柱/墙竖向逐跨算上口、下口差 ≤ 1 mm |
| 方位 | 几何 | 反算每个 `ORI` 的 Y 轴方位，与柱链方向集合求差集 = 空 |
| 几何关系 | 几何 | 贴柱构件距柱心、偏移正交、朝围合范围内侧 |

**数字要两条路独立算**：一条从尺寸表常量来，一条从"跨数 × 每跨构件数"来，两者必须相等。

## 十、校验器三条铁律（比宏更容易出错的地方）

### 10.1 禁止按"第 N 个构件"取值

真事：某脚本按"每 SUBS 第 5 个 BOX 是接线盒"取值；灯箱从 1 个拆成 3 个后第 5 个变成灯具，
脚本报"645 个全部不合格"，而宏是对的。
**一律按可辨认属性识别**（尺寸/名字/DESC）；识别不到就报错，不许退化取第一个。

### 10.2 静态检查按真实语义算，不按字段字面算

真事：把 `EXTRU` 的 `HEIGHT` 当竖向高度，但 `HEIGHT` 已是**水平拉伸量 25**，
于是段顶只报到 +2439.5（实际 +2500.1）。
**`EXTRU` 的竖向跨度 = 轮廓顶点的 Y 跨度**。

### 10.3 数量守恒公式不许写死当时的计数

`END == Σ(各类元素) + LOOP 数 + VERT 数`，用**实测计数**；
写死 `+ 2429 + 9716` 会在轮廓点数一变时误报。

### 10.4 宏改完先怀疑校验器

顺序：① 查它取值方式是否依赖了刚改的结构 → ② 用它自己的中间量（距离、尺寸分布）
判断是"识别错"还是"模板错" → ③ 最后才怀疑生成器。

## 十一、文件与编码纪律

| 项 | 要求 |
|---|---|
| 编码 | `.mac` / `.pml*` = **GBK 无 BOM**（PDMS 按 ANSI 读） |
| 行尾 | CRLF（无孤立 LF） |
| 头尾 | `$S-` 起、`$S+` 止，中间 `ONERROR CONTINUE` |
| 生成 | 脚本生成，不手写大宏 |
| 自检 | 无 BOM / 能按 GBK 解码 / `LF 数 == CRLF 数` |

## 十二、交付前 10 条自查（全部可脚本化，不要用眼睛看）

1. `END` 对得上；2. 父子类型合法；3. 无重名；4. 属性齐全（BOX 三项尺寸、PYRAM 五项、EXTRU 有 HEIGHT+LOOP）；
5. 无负/零尺寸；6. 命令词白名单；7. `ORI` 形式统一；8. 关键尺寸逐项回归；
9. 相接性（缝隙 ≤ 1 mm）；10. 编码三行。

## 十三、反例速查

| 反例 | 后果 | 正解 |
|---|---|---|
| `NEW STRU /A/B` 当路径用、不 `END` | 全部元素塌一层 | 见 §一 |
| `NBOX` 挂 `SUBS` | 结构非法 | 挂被挖的 BOX 下 |
| `NBOX` 用绝对坐标 | 洞口飘走 | 相对父 BOX 只给局部 Z |
| `ORIEN Z IS … AND Y IS …` | 官方 0 实例 | `ORI Y IS … AND Z IS …` |
| `EXTRU` 的 `POS` 当中心 | 实体偏出半个拉伸量 | 退 `height/2` |
| 立面轮廓当平面截面 | 形状完全不对 | 认视图（§3.2 / §7.6） |
| 构件手工命名 | 跨里反复重名 | 不命名或全局唯一编号 |
| 大宏手写 | 改一处忘三处 | 脚本 + 校验链 |
| 校验器按序号取值 | 假报警，掩盖真问题 | 按属性识别（§10.1） |
