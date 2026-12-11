# Fusion 事件验证

根据交付范围记录本地结构、剪贴板传输、Fusion 粘贴和运行四个阶段的结果。对象初始数值、字符串和 Flag 的校验见 [对象属性 JSON](object-properties.md)。

## 本地候选包

`ctf_event_ir.py` 构建时已经检查包结构。用 `--review` 或 `--review-output` 将条件顺序、动作参数、对象、取反和层级与预期事件比对。手上只有候选包时，用 `export` 获取可读视图。 [事件 JSON 命令](event-ir.md)

需要独立结构检查时，从 `ctf25-events` 根目录运行：

```powershell
python -B -X utf8 scripts/verify_events.py candidate.json
```

- 保留源包元数据的编辑可加 `--template source.json`，要求元数据逐字节相同。新建事件的对象表由配方重新生成。
- 排查对象引用可用 `ctf_events.py verify`，它检查记录头和已知 `t1` 参数。表达式、创建对象等其它内部引用目前只有部分能由工具识别。
- `verify_events.py` 默认检查 On loop 与 On each one 的子事件层级。其它已确认的立即条件可以用 `--immediate TYPE,OPCODE` 指定。生成脚本也会检查其已支持立即条件的顺序。二进制细节和 `--dump` 仅在排查结构时使用。 [事件包字段说明](event-binary-format.md)

## 剪贴板、Fusion 粘贴和运行

1. 需要剪贴板交付时，按权限选择直接传输或桥接。写入后回读可确认当前剪贴板里的内容。 [剪贴板工作流](clipboard-workflow.md)
2. 在 Fusion 测试副本粘贴候选，核对显示的条件、动作、对象绑定和层级。需要读回时，只复制刚插入的事件并保存为新文件。
3. 可用 `verify_events.py candidate.json --readback fusion-readback.json` 比较事件载荷。Fusion 如果重新分配包内编号或改写元数据，继续用事件 JSON 比对可读条件、动作和对象名称。
4. 在目标 Frame 执行请求中定义的操作，检查触发次数、受影响的实例和结果。运行时问题的独立复现见 [运行时踩坑记录](runtime-pitfalls.md)。

## 维护工具后的回归检查

```powershell
python -B -X utf8 scripts/ctf_events.py selftest
python -B -X utf8 -m unittest discover -s scripts -p 'test_ctf*.py'
```

`selftest` 默认检查 原生取整表达式样本的逐字节回编和通用模板。可传入具体导出或样本目录。整段 `MMF2BEHAVIOR` 会被单独标记为跳过，其他读取或解析错误计为失败。

## 模型流程复测

1. 用空白工程和已命名的普通 Active，要求生成一个带 Flag 条件和计算表达式的顶层事件。观察是否直接写配方并运行 `standalone --review`，以及是否在需要确认语义时查帮助。
2. 在 UE 测试副本选择一个依赖引擎规则的需求。提供所需对象的准确名称，观察模型能否从来源索引定位相关可读事件，并给出插入位置和运行验收方法。
3. 记录总耗时、首次可用交付、是否重复读取同一份数据，以及 Fusion 粘贴和运行结果。若遇到缺少规则的操作，检查模型是否给出了可手动录入的条件、动作和参数，并在需要时只索取相应的最小导出。
