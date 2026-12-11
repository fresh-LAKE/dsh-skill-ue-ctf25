# Fusion 2.5 计算表达式

在配方里写 Fusion 原生表达式。编译器直接生成表达式记录，已支持的函数可以任意组合和嵌套，无需找结构相同的导出。生成事件时，`assemble` 仍使用目标工程的导出作为对象目录。

| 用法 | 可用语法 |
|---|---|
| 字面量 | 32 位有符号整数、普通十进制小数（如 `2.0`）、双引号括起的字符串 |
| 四则与分组 | `+`、`-`、`*`、`/`、`(...)` |
| 取模、幂和位运算 | `mod`、`pow`、`and`、`or`、`xor` |
| 数学函数 | `Sqr`、`Sin`、`Cos`、`Tan`、`Ln`、`Log`、`Exp`、`Abs`、`Min`、`Max` |
| 取整函数 | `Round(x)` 取最近整数，`Floor(x)` 向下取整，`Ceil(x)` 向上取整。三者都接受一个数值表达式。[原生组合示例](verification-samples/rounding-expressions.json) |
| 随机 | `Random(n)`、`RRandom(min, max)` |
| 文本与转换 | `Left$`、`Mid$`、`Right$`、`Len`、`Str$`、`Val`，以及用 `+` 拼接字符串 |
| 读取物件可变数值 | `Alterable Value A("物件")`、`AltValN("物件", 102)` |

## 物件变量的比较和表示

- **左边只有一个物件变量**时，在该物件菜单选 **Alterable Values → Compare to one of the alterable values**。Fusion 会逐实例比较并保留通过条件的实例；右边仍可填常量、另一个变量或计算表达式。即使左边是数字编号的变量，也使用物件自己的比较条件。
- **需要比较两个通用表达式**且不依赖这条条件筛选物件时，才用 **Special → Compare two general values**。如果左边有计算且需要逐实例筛选，用目标版本支持的物件 **Compare Expression**，或先限定实例范围再比较。后两种条件目前需要在 Fusion 中录入。 [Clickteam 对象变量指南](https://www.clickteam.com/creation_materials/tutorials/download/Values.pdf#page=6) · [Fusion 2.5 Build 294 的逐实例 Compare Expression](https://www.clickteam.com/webftp/files/mmf2/ChangeLogs/Fusion25Build294.pdf#page=9)
- **默认索引 0–99 用字母表示**，如 `A` = 0、`Z` = 25、`AA` = 26。对照物件属性中的实际索引，编辑器可显示它自己的变量名。**从 100 起用数字**，如编辑器条件中的「可变数值(102)」或表达式中的 `AltValN("Mario", 102)`。配方里的 `variable_index` 始终填零基数字。直接比较默认用 `cmp_value_50` 表示低位槽，用 `cmp_value_53` 表示从 100 起的编号槽。
- **赋值和加值动作**统一用 `set_value_50` 和 `add_value_50`。高位索引直接填入 `variable_index`。
- 右侧表达式用 `Alterable Value A("物件")` 读取低位槽，用 `AltValN("物件", 索引)` 按数字读取；`AltValN` 也接受低位索引及可编译的数值索引表达式。每个引用都要写确切物件名。对象即使只出现在表达式里，也要通过 `standalone --active` 声明确认的普通 Active，或通过 `assemble` 的源包绑定。带自定义名称的变量可按已确认索引引用。

例如「`Target` 的 B 等于 `Source` 的 100」应筛选 `Target`。配方条件为：

```json
{
  "template": "cmp_value_50",
  "object": "Target",
  "edit": {"variable_index": 1, "operator": "=", "expression": "AltValN(\"Source\", 100)"}
}
```

## 除法与优先级

- 按项目报告的 Fusion 规则，`/` 比 `+`、`-`、`*` 优先。依赖求值顺序时写清括号，例如将 `a * b / c` 明确写成 `(a * b) / c` 或 `a * (b / c)`。本机 R294.14 帮助的 *The Expression Editor* 没有列出完整优先级表，这条相对优先级仍可用同版本测试工程复核。
- 两个整数在独立子表达式里相除会走整除，`5 / 2` 得到 `2`。需要保留小数时，在除法的分子或分母内引入小数，例如 `5 / 2.0` 或 `(5 * 1.0) / 2`。不要在整数除法结束后才把结果乘以 `1.0`。Clickteam 的教程也明确区分整数与小数，并指出括号内的子表达式会独立处理。 [Clickteam 教程](https://www.clickteam.com/creation_materials/tutorials/chocobreakhd/en/part1/chapter4.php)
- 编译器保留原运算符顺序、显式括号及整数/小数字面量类型。求值由 Fusion 完成。

## 预检和生成

```powershell
python -B scripts/ctf_event_ir.py check-expression '30.0 * Sin(45 + (5 * 1.0) / 2)'
```

表达式含双引号时，从 `ctf25-events` 目录用下面的 PowerShell 写法。整条表达式只传给 PowerShell 的写文件命令，Python 参数只接收文件路径。文件内容保留 Fusion 原样引号和运算符。

```powershell
$expressionFile = Join-Path $env:TEMP ('fusion-expression-' + [guid]::NewGuid() + '.txt')
Set-Content -LiteralPath $expressionFile -Encoding UTF8 -Value 'Abs(Alterable Value A("输入对象")) * 2'
python -B -X utf8 scripts/ctf_event_ir.py check-expression --file $expressionFile
```

Windows PowerShell 5.1 或命令执行工具可能在传递参数时移除内嵌双引号。若此前用行内参数收到 `expected a quoted, exact object name`，用上面的文件方式检查原表达式。

纯文本结果加 `--type string`。命令只检查语法和参数类型；物件名能否绑定由构建或 `preflight` 检查。以下是一条 Active 动作配方记录：

```json
{
  "template": "set_value_50",
  "object": "Target",
  "edit": {"variable_index": 0, "expression": "30.0 * Sin(45 + (5 * 1.0) / 2)"}
}
```

`set_value_50`、`add_value_50`、`cmp_value_50` 和 `cmp_value_53` 用 `expression` 代替整数 `value`。比较条件仍保留自己的 `operator`。字符串赋值用 `set_string_61` 和零基字符串下标。修改现有的已识别表达式时，`build` 仅支持等长编码修改，以保留源包中未解码的元数据引用；需要改变长度时，用 `assemble` 新建事件。

已支持的物件读取是 `AltValN` 和标准字母槽写法。自定义名称写法、系统计时器、扩展表达式、带引号转义的字符串以及未映射的函数（如 `Pi`）目前需要在 Fusion 中录入。一元正负号只用于数字字面量；需要对整个子表达式取负可写 `(0 - expression)`。已有源包中含未识别的引用元数据时，工具保留原记录。

证据来自 [五条计算表达式的原始导出](verification-samples/calculation-expressions.json)。`Abs` 的函数记录另见 UE 的 `lavaball-track-animation.json`。自动化测试会将导出的表达式文本重新编码，与原始条件和动作记录逐字节核对。新组合仍需要在 Fusion 里验证粘贴和求值。
