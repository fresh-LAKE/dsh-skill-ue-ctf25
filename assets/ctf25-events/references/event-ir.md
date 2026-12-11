# 面向 AI 的事件 JSON

## 编辑已有事件

`ctf_event_ir.py` 把 `CF_CNCV25_EVENTS` 转成适合阅读和修改的 JSON。原始事件包充当构建底稿，工具用事件载荷的 SHA-256 绑定两份文件。这样 AI 只需查看事件结构和已知参数，原包负责保留未解码的表达式、对象图标和其它元数据。对于陌生操作，先看 [任务流程](task-workflow.md)。

输入已经是 `cf-cnc-v25-event-ir/1` 时，直接读取该文件即可。编辑时使用绑定的原始事件包作为 `build` 的第一个参数，事件视图作为第二个参数。UE 随包视图和原包的对应关系见 [UE 来源索引](../../ue-ctf25/references/source-index.md)。

在 skill 根目录运行。如果剪贴板里是整段 Behavior，先在 Fusion 事件编辑器里选择并复制具体事件，再直接读取并保存为剪贴板 JSON。没有直接剪贴板权限时，按桥接步骤导出。 [剪贴板工作流](clipboard-workflow.md)

```powershell
python -B -X utf8 scripts/ctf_event_ir.py export source.json events.json
python -B -X utf8 scripts/ctf_event_ir.py build source.json events.json candidate.json --review
```

大包可在 `export` 后加 `--start 160 --count 20`，只给 AI 第 160 至 179 条事件（序号从 0 开始）。构建时保留原包全部事件。视图也接受完整的原始事件 `.bin` 作为源。

JSON 列出事件顺序、层级、条件、动作、对象名与 opcode。每条记录的 `edit` 对象列出可可靠修改的字段。例如：

```json
{"variable_index": 0, "value": 24}
```

脚本能识别常见 Active 整数比较、设置与加值、标志编号、玩家输入掩码，以及样本中的固定文本循环名和整数次数。未识别的表达式与 opcode 显示参数类型和长度，构建时保留原记录。`edit` 以外的字段用于核对。若要改事件结构，使用配方生成新事件。已有事件中的循环名只能按相同的 UTF-16 长度修改，以免改变未解码元数据中的位置引用。重命名时一起检查调用端和回调端。

构建会先确认源包可逐字节重建，再检查生成结果。 [事件验证](event-verification.md)

## 用模板编写新事件

用 `templates --find` 查询相关条件和动作、对象绑定以及各模板的 `edit` 字段。按目标对象情况选择命令：

```powershell
python -B -X utf8 scripts/ctf_event_ir.py templates --find 'alterable value'
python -B -X utf8 scripts/ctf_event_ir.py standalone recipe.json candidate.json --active Controller --review
python -B -X utf8 scripts/ctf_event_ir.py assemble target.json recipe.json candidate.json --review
```

每个普通 Active 用一个 `--active` 声明，包括只出现在表达式中的物件。涉及限定符时用 `assemble` 从目标导出绑定名称和编号，`overlap_group` 的 `other` 填限定符名。两种生成模式都按配方顺序生成顶层事件。配方中按准确名字填写 `object`，包内 ID 由工具分配。无需编辑参数的记录可省略 `edit`。引擎专用模板目录通过 `--extra-templates` 加入。

用 `objects target.json` 查看目标包的对象目录。只有对模板覆盖或目标输入有疑问时才另用 `preflight`，如 `preflight standalone recipe.json --active Controller`。 [交付路径与诊断处理](task-workflow.md#决定如何交付)

## 保存审核结果

构建时用 `--review` 在终端输出事件审核，或用 `--review-output review.json` 直接保存 UTF‑8 文件。用 PowerShell 查看文件开头时可运行 `Get-Content -LiteralPath review.json -Encoding UTF8 -TotalCount 30`。

## 模板字段速查

- `key_press`、`on_loop` 和 `on_foreach` 必须作为顶层事件的首个条件。`key_repeat` 是按住时持续检测。`start_loop` 要填正整数次数，循环调用和回调共用 `loop_name`。
- Flag 模板接受编号 0–31。自定义 Flag 名称可在物件属性中查询。`flag_off` 检查关闭状态，`set_flag_on` 打开标志。`not_overlap_group` 使用样本中的取反条件。 [对象属性 JSON](object-properties.md)
- 数值运算填 `edit.expression`，替代 `edit.value`。字符串赋值用 `set_string_61` 和 `edit.expression`。 [计算表达式与物件变量比较](calculation-expressions.md)
