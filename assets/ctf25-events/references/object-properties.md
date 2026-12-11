# 对象属性剪贴板 JSON

在 Fusion 的对象属性 **Values** 页复制的 Alterable Values、Alterable Strings 和 Flags，可以用 `ctf_properties.py` 解码、编辑、生成或验证。运行时读写这些属性的条件和动作使用 [事件 JSON](event-ir.md)。

## 导出与生成

在 Fusion 复制某一类属性。有剪贴板权限时，直接读取该格式并保存到任务目录。没有直接权限时才用桥接导出。以下转换命令从 `ctf25-events` 目录执行，路径替换为本次任务文件。 [剪贴板工作流](clipboard-workflow.md)

```powershell
python -B -X utf8 scripts/ctf_properties.py export capture.json properties.json
python -B -X utf8 scripts/ctf_properties.py build properties.json candidate.json --review
python -B -X utf8 scripts/ctf_properties.py verify candidate.json
```

需要把审核结果存为文件时，加 `--review-output review.json`，脚本直接写入 UTF‑8。

同一份捕获含多种属性格式时，用 `export … --kind values`、`--kind strings` 或 `--kind flags` 选择。也可以直接编写以下格式的 JSON，再运行 `build`。每份 JSON 对应一种属性。

```json
{
  "format": "cf-fusion-object-properties/1",
  "kind": "values",
  "records": [
    {"index": 0, "name": "", "value": 0},
    {"index": 5, "name": "生命值", "value": 12}
  ]
}
```

| `kind` | 剪贴板格式 | `value` |
| --- | --- | --- |
| `values` | `MMF2VALUES` | 有符号 32 位整数。Fusion 对象属性面板中的可变数值初值只支持整数 |
| `strings` | `MMF2STRINGS` | JSON 字符串，允许空字符串 |
| `flags` | `MMF2FLAGS` | JSON 布尔值 `true` 或 `false` |

初值需要表达小数时，可以用缩放后的整数，并把单位写进变量名。例如「角速度（十分之一度）」的初值设为 `15`，表示 `1.5°`。在运行时表达式中用该值除以 `10.0`，保留小数部分。 [Fusion 计算表达式](calculation-expressions.md)

`index` 是从 0 开始的内部索引，同一文档内唯一。保留原索引与顺序，允许跳号。空 `name` 表示没有自定义名称。属性包没有目标对象名，粘贴时由 Fusion 当前选择的对象决定目标。Fusion 会尝试按原索引粘贴，遇到占用时可选择替换或新建索引。若事件依赖具体索引，粘贴后核对编号。 [Clickteam 官方复制与粘贴说明](https://www.clickteam.com/webftp/files/mmf2/ChangeLogs/Fusion25Build294.pdf#page=4)

## 导入与检查

导入会替换当前剪贴板内容。获得授权且有直接权限时，直接写入对应属性格式。以下是缺少直接权限时的字符串桥接命令。

```powershell
powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File .\scripts\ImportAndVerify.ps1 -Path .\candidate.json -FormatName MMF2STRINGS
```

在 Fusion 选中目标对象，在属性面板对应类别粘贴。核对名字、初值和索引。需要验证 Fusion 实际接收的内容时，从 Fusion 重新复制该类属性，再运行 `export` 比对。工具的 `verify` 检查数据完整性和逐字节回编。剪贴板回读和 JSON 校验通过后，仍需在编辑器里核对粘贴结果。 [剪贴板工作流](clipboard-workflow.md)
