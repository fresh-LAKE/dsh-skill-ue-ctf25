# UE 引擎约定

查帧执行顺序、暂停、组归属、图层和全局状态时用这份说明。字段、参数、返回值和回调名见 [Process Start API](process-start-api.md)。Mario 专用行为见 [Mario 变量](mario-variables.md)。

## Frame timing and pause

- 此工程主要使用物件 Behavior。帧事件包含兼容设置、初始化和对象库。事件顺序为帧事件、Behavior、全局事件。
- Process Start 先处理暂停与恢复。暂停关闭时调用 `frame_start`，然后准备碰撞箱和图层并执行 MovingBlock 补正。补正结束后调用 `movingblock_fix_end`，后面还有 Instance、Gravity 和 Movable 的处理。需要确定回调执行时机时，查调用方事件。 [Process Start Event](original-code/process-start.txt#L34)
- Process End 的 `frame_end` 处理器负责新实例初始化、移动实心上的骑乘补正、Bouncing 动画、`camera` 和背景图层恢复。随包片段记录的是处理器，目标工程的全局或核心事件负责保留调用入口。 [Process End Event](original-code/process-end-conversation.txt)
- UE 手册说明内置暂停默认禁用。启用暂停时，Instance 的物件行为通常检查 `1000 <> -1`，其他物件通常检查 Pause 物件的 Pause Flag。核心回调的条件以实际调用处为准。
- 按 UE 手册，移动实心的运动事件应放在 `frame_start` 与 `frame_end` 循环之外，保留这两个阶段的位置和角度快照用于补正。频繁调用 ForEach 时，限定相关实例并考虑事件开销。 [UE 手册](UE%20Manual-extracted.txt)
- Process Start 的 `Group.Gravity` 初始化可以按默认设置重写重力方向 `102`。依赖自定义初值或重置行为时，检查实际筛选和调用顺序。 [默认重力写入](original-code/process-start.txt#L1755)

## Inferring qualifiers from object code

物件事件导出可能缺少限定符设置。优先查看物件自身的 `init`，再查其 Behavior 中对自身 UE 变量的读写。例如使用自身的 100–199 重力变量时，默认推断属于 `Group.Gravity`。显式归属标记（如 Gravity 的 `1011 = 1`）是更强的证据。Block 和 PowerUp 等共享编号段时，按具体变量用途与标记区分。引用其他物件的变量只能说明被引用物件的用途。目标 Frame 的实际限定符设置优先。

- **新物件**：交付时列出所需限定符，请用户在 Fusion 的物件属性中手动加入。粘贴事件数据只会写入事件。
- **已有物件**：请求涉及某个限定符的功能，而物件代码中没有归属迹象时，询问是否已加入或能否添加。等待时可先完成独立部分。

随包样本的限定符编号为 Instance 0、Gravity 1、Movable 2、Solid 3、Platform 4、Water 5、MarioAni 6、Enemy 7、Shell 8、HardShell 9、EnemyTurn 10、Lava 11、PowerUp 12、MovingBlock 13、Block 16、AutoPlace 17。构建限定符引用时，从目标工程导出绑定实际编号。 [事件配方命令](../../ctf25-events/references/event-ir.md#用模板编写新事件)

## Layers, audio and global state

保留 `sys_setting`、`level_back`、`level_main`、`level_info`、`level_circle`、`sys_pause` 和 `sys_overlap`。物理处理临时使用 `sys_overlap`。保持 `level_back` 与 `level_main` 的滚动一致，并避免其他背景遮挡 `level_back`。

通过 Audio 物件按声道索引的变量调整音量，UE 音频管理器会覆盖直接设置的声道音量。全局游戏状态由 Globalvar 保存。重启 Frame 要使用引擎的保存和恢复回调。随包手册说明，直接使用 `Restart current frame` 会跳过普通 Frame End，并重置全局物件的变量。 [UE 手册](UE%20Manual-extracted.txt)

## MovingBlock 补正内部状态

原文的 MovingBlock Private 子组用 ForEach 筛选物件。只有排查补正流程或内部状态冲突时才需要这些临时变量。

```text
30000: 踩上的重力对象总数
30000+: 踩上的重力对象 Fix 值

-----以下是补正相关临时变量-----

--Group.MovingBlock--

351: 旋转补正 X
352: 旋转补正 Y
353: 旋转角度
354: 补正 x 速度
355: 补正 y 速度
359: 记录图层
360: 用于筛选

--Group.Instance & Gravity--

351: 初始x坐标
352: 初始y坐标
353: 新x坐标
354: 新y坐标

356: Push 是否成功
357: 补正最大值与方向
358: Push 筛选
359: 踩上补正筛选
360: 用于筛选
371: 左累积 x 速度
372: 右累积 x 速度
373: 上累积 y 速度
374: 下累积 y 速度
375: 补正 x 速度
376: 补正 y 速度
```

[Process Start Event · 516–548](original-code/process-start.txt#L516)
