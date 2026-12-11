# Process Start API

按限定符、变量编号或回调名查阅。这里记录共享接口的配置字段、调用方式、参数、返回值和回调。代码块摘自随包 Process Start 注释。实际调用条件可在原文对应事件中核对。 [引擎约定](engine-conventions.md) · [Mario 变量](mario-variables.md)

## Bouncing 碰撞箱

```text
Bouncing 动画碰撞箱
3000 = 1: 开启
3001: 动画切换间隔
3002: 动画帧数
3003: 当前动画序列
3004: 当前动画帧
```

[Process Start Event · 42–47](original-code/process-start.txt#L42)

## MovingBlock 踩上检测（is_mario_stand_on）

在 `Group.MovingBlock` 上以 ForEach 调用 `is_mario_stand_on`。

```text
踩上检测
Returns: var. 350 =1/0
调用后请务必重置 var.350 = 0
```

[Process Start Event · 450–452](original-code/process-start.txt#L450)

## MovingBlock 配置和内建运动

启用内建运动后，在所选 MovingBlock 上调用 `init_movement`。仅使用 MovingBlock 的物件可用自己的初始化标志。[轨道火球初始化](original-code/lavaball-track-init.txt)

```text
使用变量 300~399

300=-1: 禁用
      = 0: 未定义
      = 1: 运动
      = 2: 掉落
      = 3: 漂浮

301= 0: 踩上正常补正
      = 1: 仅补正重力方向
      = -1: 禁用踩上补正

320: 初始角度
321: 初始x坐标
322: 初始y坐标
323: 新角度
324: 新x坐标
325: 新y坐标

326=1: 禁用补正一帧（用于传送）
328: 传送带速度 X
329: 传送带速度 Y

-----以下为内建运动系统使用变量-----

302: x速度
303: y速度

304=0: 开始时运动
      =1: 马里奥踩上运动
      =2: 任意重力物件踩上运动

305=0: 反向后停止
      =1: 反向后转向
      =2: 反向后渐变转向

306=0: 四方向停止
      =1: 四方向转向
      =2: 四方向渐变转向

307=1: 马里奥踩上掉落
      =2: 任意物件踩上掉落

308=0: 踩上掉落后禁用检测
309=0: 踩上掉落后禁用恢复

310: 渐变参数

311: 运动x速度
312: 运动y速度

313=0: 正常
      =1: 反向

314=0: 待检测踩上
      =1: 开始运动

315: 渐变转向距离x
316: 渐变转向加速度x
317: 渐变转向距离y
318: 渐变转向加速度y
319= 0: 渐变转向关闭
      = 1: 渐变转向开启

327: 掉落速度记录

330: 漂浮振幅
331: 漂浮角速度
332: 漂浮原点 X
333: 漂浮原点 Y
334: 漂浮相位（初值应为 0）

注：掉落运动还使用了 Group.Gravity 类似的参数
```

[Process Start Event · 859–931](original-code/process-start.txt#L859)

## AutoPlace 与 Instance 碰撞补正

AutoPlace 用于最后兜底的逃逸补正，现有说明同时适用于 Instance 内的同一组参数。 [Instance 内的 AutoPlace 注释](original-code/process-start.txt#L1412)

```text
此组已整合至 Group.Instance
同时属于此组和 Group.Instance 没有效果

使用变量 500~599
本组不处理穿透实心

500=0：启用
      =其他：禁用

501=0：寻找最优解
501=1：强制向上
501=2：强制向下
501=3：强制向左
501=4：强制向右

502: 最大值（默认为 12）

599：防穿墙标记
598：原始x坐标
597：原始y坐标
596：搜索遍历值

优先级：上>下>左>右
```

[Process Start Event · 1146–1168](original-code/process-start.txt#L1146)

## Instance 陷入实心补正（instance_place_fix）

先为选中的 Instance 设定所需参数，再在其上以 ForEach 调用 `instance_place_fix`。参数保留在物件上，每次调用时明确设定所需值，并用 `1099` 核对结果。

```text
Foreach 函数手册：

instance_place_fix：陷入实心补正
-Argument:
--1098: 需要检测的实心类型（参见实心说明）
--1097 = 1: 无视 Backdrop & Group.Solid
--1096 = 1: 无视 Group.Platform
--1095: 方向（角度制）
--1094: 最大深度
--1093 = 1: 禁用最大深度
-Return:
--1099 = 1: 执行成功
            = 0: 未执行（超过最大深度）
```

[Process Start Event · 1317–1329](original-code/process-start.txt#L1317)

## Instance 生命周期与限定符标记

Instance 是 Gravity 和 Movable 的基础。`1000 = 1` 为正常态。需要立即初始化时，先同步显示坐标与浮点可变数值 X/Y，设置初始化状态，再调用逐实例的 `init`。运行中可能遇到内部临时状态（如 `-2`），应按实际事件判断。

```text
Gravity 和 Movable 依赖此组
使用变量：1000~1099
1000=-1: 禁用该对象所有相关事件
        = 0: 初始化，完成后赋值为 1
        = 2: 恢复，完成后赋值1
需要注意的是，在编写物件行为的时候也应注意加上这个条件

1001= 1: 下一帧即销毁（模拟绘制功能）
你可以创建一个 Instance，并将其变量 1001 赋值为 1，这样它在下一帧就会被销毁，从而达到“绘制”的目的；
但如果需要用的话，一定要节约！！！

1002=-1: 不进行碰撞检测（对 Group.Gravity, Movable 等均适用）
        = 0: 正常碰撞检测
        = 1: 马里奥实心
        = 2: 敌人实心

1003= 0: 不禁用
        = 1: 出屏禁用
        = 2: 禁用直到入屏

1004= 1: 被运动实心挤

1005= 1: 调整图层至 level_back

1011=1: 对象属于 Group.Gravity
1012=1: 对象属于 Group.Movable
1013=1: 对象属于 Group.MovingBlock
1014=1: 对象属于 Group.Enemy
        =2: 对象属于 Group.Shell
        =3: 对象属于 Group.HardShell
1016=1: 对象属于 Group.Block
        =2: 对象属于 Group.PowerUp
1019=1: 对象属于 Group.Solid
        =2: 对象属于 Group.Platform
统一采用变量X Y作为坐标变量，并调用初始化 foreach
```

[Process Start Event · 1588–1624](original-code/process-start.txt#L1588)

## Gravity

`102` 使用角度制。正向重力位移的单位向量为 `Cos(102)`、`-Sin(102)`，对应屏幕 X、Y。相关回调有 `gravity_down_finished` 和 `gravity_up_finished`。 [重力位移](original-code/process-start.txt#L2010) · [Fusion 方向规则](../../ctf25-events/references/directions.md)

```text
使用变量 100~199

100=-1: 禁用
      = 0: 在地面上
      = 1: 在空中

101：速度
102：重力方向（角度制）
103：空中加速度
104：空中减速度
105：水中加速度
106：水中减速度
107：空中最大速度（=0为无限制，<0为上浮）
108：水中最大速度（=0为无限制，<0为上浮）

109= 0: 应用加速度

180: 坦克滚屏相关
190: 用于变量比较
```

[Process Start Event · 1727–1745](original-code/process-start.txt#L1727)

## Movable

移动位置处理完成后可接入 `movable_place_finished`，实际调用条件以目标事件为准。

```text
使用变量 200~299

200=-1: 禁用

201：速度
202：移动方向（角度制）

203：碰撞行为
=-1：什么都不发生
= 0：停止，速度（201）归 0
= 1：反向（方向角+180）
= 2：返回 204 = 1，后续处理交由物件

205：斜坡容错
```

[Process Start Event · 2243–2256](original-code/process-start.txt#L2243)

## Enemy 与 Shell

```text
400=0: 正常
      =1: 死亡

401=-2: 不与龟壳和无敌星进行判定
      =-1: 不与龟壳进行判定
      = 0: 能被普通龟壳砸死
      = 1: 能反死普通龟壳但能被硬壳砸死

402=0: 能被岩浆搞死
404=0: 出界销毁
405=0: 能被挤死
406=0: 能被顶死（有重力且在地面上时）

403=1: 位于 level_back 图层的调整
```

[Process Start Event · 2465–2478](original-code/process-start.txt#L2465)

## Solid 与 Platform

Platform 用于单向碰撞。

```text
属于 Group.Solid & Platform 的对象不应该属于其他组，否则碰撞检测会失效（CTF 的 bug）
然而这里仍然有声明事件
组 Instance 中也仍然提供了自动禁用的选项
以作备用

如果你有非常迫切的需求，可以尝试自行修改大部分相关碰撞检测事件，思路如下：
1. 移动 Group.Solid & Platform 对象和待检测对象至图层 "sys_overlap"
2. Group.Solid & Platform 对象执行: add backdrop as obstacle
3. 待检测对象使用 overlapping backdrop 条件进行检测
4. delete all created backdrop in layer "sys_overlap" 并将两个对象移回原图层

如你所见，这个过程非常繁琐
而且性能非常低下
所以我没有采用这种模式
总之，Clickteam 傻贲
使用变量 900~999
900=-1: 禁用
      = 0: 普通实心
      = 1: 马里奥实心
      = 2: 敌人实心

901= 1: 调整图层至 level_back
```

[Process Start Event · 2787–2809](original-code/process-start.txt#L2787)

## Block

```text
使用变量 600~699
-----以下为 Group.Block API-----

600=0: 正常
      =1: 被激活
（请调用 Foreach 以激活 Block，不建议直接修改此项）

Foreach "block_activate": 激活 Block，使用默认 Sprout 方向
Foreach "block_activate_manual": 激活 Block（请事先设置好 var.610）

601=-1: 隐藏
      =0: 正常（未初始化）
      =1: 正常

602=0: 未放入 PowerUp
      =1: 已放入 PowerUp（顶出后不会被重置）
      =-1: 无效化 PowerUp

603=0: 二级状态自动蘑菇
604: 默认 Sprout 方向，默认值为 90
605: 强度（默认为 -1，砖块为 0）

610: Sprout 方向，由激活对象设定

620: 记录 Alpha 值的临时变量
621: 记录图层的临时变量
622: 记录动画序列的临时变量
623: 筛选用的临时变量

Foreach "block_create_bump": 用于创建顶判定

以下 Foreach 可能需要自行补充内容
Foreach "block_activated": 激活 Block 之后的 Setup
Foreach "block_activate_failed"：激活失败（小个子顶砖）
```

[Process Start Event · 2831–2864](original-code/process-start.txt#L2831)

## PowerUp

```text
-----以下为 Group.PowerUp API-----

650=-1: 被装入
      =0: 正常
      =1: Sprout 状态

651: Sprout 速度，默认为 1（≤0为禁用，需要物件自行处理，如金币）
652=1: 二级状态标识，用于判定自动蘑菇

660: 装入 Block 对象的 Fixed 值
661: Sprout 方向，由 Group.Block 设定，默认 90
662: 记录图层的临时变量
663: 记录相对 Block X
664: 记录相对 Block Y
665: 计数用
666: 检测是否存在相对 Block

Foreach "powerup_sprout": 开启 Sprout

以下 Foreach 可能需要自行补充内容，其中 Group.Gravity/Movable 会自动进行相关禁用/恢复
Foreach "powerup_disable": 禁用正常状态
Foreach "powerup_recover": 恢复正常状态
Foreach "powerup_sprouted"：进入 Sprout 状态（通常用于设置音效）
```

[Process Start Event · 2866–2888](original-code/process-start.txt#L2866)

## Gravity 砸砖与顶砖

```text
-----以下为 Group.Gravity 专属砸砖 API-----
690: 顶砖强度
691: 砸砖强度
692=1: 创建顶砖判定
699=1: 可以顶砖
698=1: 可以砸砖

695: 用于筛选

Foreach "gravity_hit_block_up": 顶到砖
Foreach "gravity_hit_block_up_failed": 顶砖失败
Foreach "gravity_hit_block_down": 砸到砖
Foreach "gravity_hit_block_down_failed": 砸砖失败
```

[Process Start Event · 2890–2902](original-code/process-start.txt#L2890)

## Movable 砸砖

```text
-----以下为 Group.Movable 专属砸砖 API-----
680: 砸砖强度
689=1: 可以砸砖

685: 用于筛选

Foreach "movable_hit_block": 砸到砖
Foreach "movable_hit_block_failed": 砸砖失败
```

[Process Start Event · 2904–2911](original-code/process-start.txt#L2904)
