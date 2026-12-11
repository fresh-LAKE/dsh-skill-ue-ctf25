# 从需求到 Fusion 事件

## 先定事件语义

在开始生成前，用几行确定 **触发条件、操作对象和实例范围、按顺序执行的动作、插入位置、可观察的验收结果**。需要恢复状态时，把恢复条件一并写清楚。名称明确时直接使用；名字不明确就尽早只问缺失的名称。

理解已有逻辑时，先找匹配的可读事件 JSON 或事件文本。UE 来源索引按对象和引擎区域列出两种视图。遇到未解码的操作，查看对应事件文本或编辑器。手上只有剪贴板捕获时，再用脚本导出所需范围。 [事件 JSON](event-ir.md)

遇到陌生功能，先查 Fusion 手册或目标对象的菜单。先把问题限制到一个操作及其参数。确定操作是否筛选实例、何时触发、参数接收数字还是文本。手册说明语义，模板目录说明工具是否能编码。二者分别查证。

| 想查什么 | 从哪里开始 |
| --- | --- |
| Active 的数值、字符串、Flag 或位置 | 目标 Active 的条件或动作菜单；数值和 Flag 也可从 [Clickteam Values 指南](https://www.clickteam.com/creation_materials/tutorials/download/Values.pdf) 开始 |
| Special 的循环、一次性条件和通用表达式 | 手册的 Immediate conditions、Expression Editor，以及编辑器里 Special 提供的操作；先确认是触发、轮询还是动作 |
| Sound 的播放、停止或通道 | 查看目标工程的采样名与 Sound 动作菜单，再用目录确认本操作是否可编译 |
| 多实例、OR 或重叠顺序 | 手册的 Conditions / OR operators、2.5+ Child events，以及 [运行时踩坑记录](runtime-pitfalls.md) |
| UE 的 Mario 变量、共享回调或帧时序 | 按问题选读 [Mario 变量](../../ue-ctf25/references/mario-variables.md)、[Process Start API](../../ue-ctf25/references/process-start-api.md) 或 [引擎约定](../../ue-ctf25/references/engine-conventions.md) |

官方帮助在 Fusion 安装目录的 `Languages/en-us/Help/mmf2.chm`。用标题、对象名、菜单项或变量的精确写法定位相关段落。需要在 UE 参考代码检查某个变量的写入时，搜索对应赋值动作，再看所属组和回调调用端。遇到手册与项目行为不一致，记录版本和复现证据。

也可以在 Clickteam 官网查 Fusion 2.5 的官方指南和版本说明。用 `site:clickteam.com` 加操作名、对象名或报错原文缩小范围。确认资料适用的 Fusion 版本和运行平台，再用目标工程的菜单或本机帮助核对具体操作。 [Fusion 2.5 官网](https://www.clickteam.com/clickteam-fusion-2-5-details) · [Fusion 2.5+ 官方功能说明](https://www.clickteam.com/clickteam-fusion-2-5-plus-feature-overview)

### 检查触发和实例筛选

- 有绿色立即条件的事件放在顶层或组容器内，并把立即条件放在本事件第一位。开始循环是动作，可由子事件触发。后续条件要保留原有门控。 [Clickteam Runtime 指南](https://www.clickteam.com/creation_materials/tutorials/download/Fusion_runtime.pdf)
- 从哪一条条件开始筛选，决定后续动作作用于哪些实例。未经条件筛选的对象类型可能让动作作用于所有实例。子事件继承父条件的筛选。`Filtered OR` 和 `Logical OR` 对不同分支的保留规则有区别，修改前查 Fusion 帮助的 “Conditions – OR operators” 和 “Child events”。
- 需要取反时，先确认目标条件在 Fusion 菜单内提供 Negate。遇到 ForEach 返回后的筛选异常或本帧重叠疑问，再查具体案例。 [运行时踩坑记录](runtime-pitfalls.md)

## 决定如何交付

先确认输入路径和准确的对象名。有明确输入和支持的模板时直接构建。命令和字段见 [事件 JSON](event-ir.md)。

指定键盘按键的单次触发用条件 `keyboard_press`，放在顶层事件首位。`edit.key_code` 填 Windows 虚拟键码，例如 U 为 85；`key_press` 的 `input_mask` 对应玩家控制映射。

按坐标筛选普通 Active 实例时，用物件自己的位置比较条件 `cmp_x_position` 或 `cmp_y_position`。配方填准确的 `object`，以及 `edit.operator` 和右侧的 `edit.value`（整数）或 `edit.expression`（受支持的数值表达式）。Fusion 的“比较两个通用值”条件不筛选该物件实例。[Clickteam 官方操作示例](https://www.clickteam.com/creation_materials/tutorials/bermuda_triangle_1/bermuda_triangle_2.html)

查询 Flag 时按意图区分条件和动作。例如 `templates --find 关闭标志` 查动作，`templates --find 标志已关闭` 查条件。看返回的 `kind`、`can_generate` 和 `edit_fields`。修改已有事件时，以目标导出的可编辑字段为准。已知但缺规则的操作按 `next` 处理；空结果可换用 Fusion 菜单名查询。

不确定表达式能否编译时，先对原表达式运行一次 `check-expression`。表达式含双引号时，写入 UTF-8 文本文件，再用 `check-expression --file PATH`，确保物件名和字符串的引号能原样到达脚本。如果当前规则不支持所用函数或对象引用，而需求只涉及有限的固定状态，可以用条件和常量动作表达。核对各状态的结果、未匹配值以及多个实例同时匹配时的行为。需要保留原表达式时，交付可录入 Fusion 的写法。 [计算表达式](calculation-expressions.md)

- **可直接编译**：目录覆盖了条件、动作和所用字段。已知普通 Active 准确名称的新顶层事件用 `standalone --active NAME --review`，每个对象声明一次。涉及限定符时用 `assemble --review` 并提供目标工程导出。两者都会生成包、做本地结构检查并打印可读核对结果。
- **可复用原事件**：使用已有的匹配事件视图，或用 `export --start N --count M` 生成一个。修改工具识别的字段，再对该视图绑定的确切源文件运行 `build --review`。保持未知记录与表达式原样。如果修改需要改变事件层级或原始参数长度，先判断新生成的独立事件是否能放到同样的位置、得到同样的行为。
- **需要补输入**：`preflight` 返回 `needs_input` 时，补拿明确缺少的对象名、包含该对象的导出或同一份源文件。返回 `correct_plan` 时，按错误位置修正配方。
- **缺少编译规则**：先交付完整的原生事件列表。需要可粘贴交付时，指出缺的是哪个物件菜单里的哪条条件或动作，列出比较符、数值或完整表达式等参数。请用户在 Fusion 只复制含这一项的原生事件行并导出，保留必要的触发、对象绑定或层级上下文。样本可取自已有事件，也可在测试 Frame 中新建。禁止生成省略必需条件或改变实例范围的候选包。

手工录入清单至少写清每行的触发、筛选条件、动作顺序、对象名、参数或原生表达式、插入位置和验收方法。对于运行时有讲究的事件，列出暂停、重置、调用顺序或多实例下的预期。查不到官方语义或工程事实时，指出需要在目标编辑器核对的具体菜单或字段。

涉及物件变量时，左边只有一个变量就选该物件自己的比较条件，让 Fusion 保留通过的实例。右边可以填 `AltValN` 等表达式。变量默认在低于 100 时用字母，从 100 起用数字。 [物件变量的比较和表示](calculation-expressions.md#物件变量的比较和表示)

## 核对与收尾

按用户要求交付事件列表或候选文件。先将构建审核与预期事件比对，再根据交付范围完成并报告必要的验证。 [事件验证](event-verification.md)

重复查找只在有新证据时继续，例如换用已知的对象类型或缩小到一个回调。补充二进制规则作为独立的工具维护任务：从最小导出与可读事件开始，记录来源，再加入模板或编码规则和回归测试。 [观察到的二进制格式](event-binary-format.md)
