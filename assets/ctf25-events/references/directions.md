# Clickteam Fusion 2.5 方向与角度

Fusion 有两套方向数值。`Angle` 使用角度制，`Sin`、`Cos`、`Tan` 的角度参数也用度数。`Dir` 使用从 0 到 31 的方向编号，一圈 32 格。两者都从朝右开始，按数学坐标系逆时针递增。

| 朝向 | `Dir` | `Angle` |
| --- | ---: | ---: |
| 右 | 0 | 0° |
| 上 | 8 | 90° |
| 左 | 16 | 180° |
| 下 | 24 | 270° |

每一格 `Dir` 对应 11.25°。编写事件时，先确认条件、动作或表达式参数使用哪套数值。将角度用于屏幕位移时，屏幕 Y 向下增大，单位向量是 `Cos(angle)`、`-Sin(angle)`。

[Clickteam 官方动画指南中的 32 方向示意图](https://www.clickteam.com/creation_materials/tutorials/download/Animations.pdf#page=5)
