# Fusion 运行时踩坑记录

| ID | 现象 | 证据状态 |
|---|---|---|
| [CTF-001](#ctf-001) | 筛选爆炸：ForEach 返回后父事件的子事件失效 | 用户报告，已归档原始导出，待独立复测 |
| [CTF-002](#ctf-002) | 重叠条件中的 B 可能仍是上一帧的 B | 用户观察，适用条件待确认 |

## CTF-001

**筛选爆炸：ForEach 返回后父事件的子事件失效**

证据是用户于 2026-11-28 导出的事件。[原始剪贴板 JSON](runtime-cases/ctf-001-foreach-selection.json) 内含 Fusion 的可读文本和 `CF_CNCV25_EVENTS` 载荷。载荷有 13 条记录（含注释与空记录），已通过结构校验且可逐字节回编。导出未记录 Fusion build、运行时、Frame 中的实际实例数或运行日志。

| 原记录（从 0 开始） | 事件 |
|---|---|
| 1 | Start of Frame 将 `Active` 的 A、B、C、D 清零。 |
| 3 | 父事件以 `Active.A = 0` 筛选实例，启动同一对象的 ForEach `test`。 |
| 5、6 | 该父事件的两个子事件分别执行 `Always → Active.C = 1` 和 `Active.B = 0 → End the application`。 |
| 8 | 独立顶层事件 `Active.C = 1 → End the application`。 |
| 9、11 | 顶层 `On each one of Active, "test"` 的子事件检测 `Active.D = 1`，并带动作 `Player 1: Set player name to ""`。初始化后 D 为 0，这个条件为假。 |

**预期与实测**。在 Frame 有匹配 Active 实例的前提下，B 或 C 路径预期会触发 `End the application`。导出注释报告，回调子事件的 Active 条件为假且带非空动作时，应用反而继续运行。让该条件成立或禁用该子事件后，应用会按预期退出。测试的可见指标是**显式结束应用**，没有证据表明触发了异常崩溃。样本也没有直接记录选中数量，筛选列表是否被清空或如何改变仍待测量。

**规避与复测**。用户建议避免在启动 ForEach 的筛选事件下再放依赖该对象的子事件。需要移出这类逻辑时，显式按原门控或 Fixed Value 重新筛选，并检查动作是否仍按原时序执行。复测时用测试 Frame，先保留原动作和顺序，逐次调整回调条件、禁用状态或动作是否存在。如果加入诊断，在可疑的同一事件行记录选中数量，并用 Fixed Value 核对实际命中的实例。R294 的 `Number of selected objects` 在对象类型未经条件筛选时可能返回总实例数，要结合实例 ID 判断。 [Clickteam Build 294 说明](https://www.clickteam.com/webftp/files/mmf2/ChangeLogs/Fusion25Build294.pdf)

## CTF-002

**重叠测试的帧延迟**

用户观察到，在某些情况下 `A overlaps B` 使用的是上一帧的 B（“a overlap b, b is last frame's b”）。记录为待验证的时序问题。Fusion 的 build、运行时、移动方式、A/B 顺序，以及 B 的哪个状态延后，当前均待确认。

最小验证用一个 A、一个 B。先固定 A，让 B 在重叠与不重叠两个位置之间切换。把移动 B 的事件放在原重叠测试之前，逐帧记录帧号、写入前后的 B 坐标与重叠结果。再分别交换 A/B 角色，以及比较仅移动 A、仅移动 B 的情况。每次只改变一个因素，预期与实测都记录进入和离开重叠的帧。

如果需求是准确检测本帧的预定位置，可在目标版本试验 R294 提供的 `Would Object 1 at (X,Y) overlap Object 2`，用同一用例验证第二个对象的状态是否符合预期。若逻辑只需要矩形区域，也可用本帧坐标显式比较矩形，另行核对其与原碰撞形状及对象筛选的差别。两种方案都记录实测结果后再采用。 [Clickteam Build 294 说明](https://www.clickteam.com/webftp/files/mmf2/ChangeLogs/Fusion25Build294.pdf)

## 如何补录

在索引分配下一个 ID，新增同名小节。保留原始证据及其来源，复测后在同一条目补上适用范围，避免把某个项目的结果推广到所有 Fusion 运行时。

```markdown
## CTF-NNN

**简短现象名称**

- 状态：用户报告 / 已复现 / 已验证规避
- 环境：Fusion build、运行时或导出器、Frame 或 Behavior 等
- 最小复现：对象种类、实例数、事件列表与顺序、触发操作
- 预期与实测：记录帧号、选中实例或动作次数，按问题选取
- 证据：原始剪贴板导出、事件文字、最小工程或运行日志的链接
- 规避与限制：分别标注待验证和已验证的方案及其适用范围
```
