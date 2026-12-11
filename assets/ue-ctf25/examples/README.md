# UE 事件示例

| 示例 | 内容和预期 | 配方 |
| --- | --- | --- |
| 空中再跳 | 单个控制器 `无限跳` 的 Flag 0 开启后，满足原配方的空中条件并按住 Fire 1，复用 UE 地面跳跃动作与音效。 | [空中再跳](infinite-jump/recipe.json) |
| Flag 控制冲刺值 | Mario Flag 2 开启期间，每帧将 AT（45）设为 72。Flag 关闭后停止写入。按目标工程核对 Flag 2 的用途。 | [Flag 控制冲刺值](mario-speed/flag-gated-speed.recipe.json) |

从 `assets/ctf25-events` 运行以下 PowerShell 命令。候选文件输出到本机临时目录。

```powershell
$examples = '../ue-ctf25/examples'
$templates = '../ue-ctf25/references/record-templates.json'
python -B -X utf8 scripts/ctf_event_ir.py standalone "$examples/infinite-jump/recipe.json" "$env:TEMP/infinite-jump.json" --active 无限跳 --active Mario --extra-templates $templates --review
python -B -X utf8 scripts/ctf_event_ir.py standalone "$examples/mario-speed/flag-gated-speed.recipe.json" "$env:TEMP/flag-gated-speed.json" --active Mario --review
```

配方和 `--active` 必须使用目标 Frame 中的准确对象名。 [剪贴板导入步骤](../../ctf25-events/references/clipboard-workflow.md)

## 空中再跳

配方用一条顶层事件直接写 Mario 的 `101`。Mario 自己的按键事件每帧会清除跳跃请求 AM，直接写入绕过了该门控。本例仍需核对事件插入位置与 `frame_start`、后续物理更新的先后关系。

运行时检查控制器 Flag 关闭时没有额外起跳，开启时满足条件才能再跳。AN 用来限制按住按键时反复起跳，AO 用来筛掉水中状态。若需要支持水面边界，单独测试入水当帧。当前配方通过本地结构检查。

mario_jump_ground 要求 Mario 在生成包中的对象 ID 为 0，因为起跳表达式内引用了它。mario_an_set 将 Mario 的 AN 设为 1，play_mario_jump 播放固定采样 mario_jump。三个动作均可省略 edit。 [模板绑定与来源](../references/record-templates.json)

## Flag 控制冲刺值

Flag 控制冲刺值是独立的局部测试。已有的 [Fusion 实测冲刺事件](../references/verification-samples/run-fullspeed.json) 和 [回读](../references/verification-samples/run-fullspeed-readback.json) 保留原始实测数据。
