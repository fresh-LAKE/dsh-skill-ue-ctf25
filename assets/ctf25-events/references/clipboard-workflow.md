# 剪贴板工作流（读 / 写 / 回读校验）

有剪贴板权限时，直接用获授权的工具读取或写入所需的 Fusion 格式。只有当前会话缺少直接剪贴板权限时，才由用户或已获授权的 Windows 交互会话运行下方的桥接脚本。仅生成、读取或校验磁盘文件时无需操作剪贴板。

写入会替换当前剪贴板内容。无论用哪种方式，都要先告知用户，并在获得授权后执行。

写入候选包前，剪贴板里可以没有 Fusion 事件格式。事件格式会随写入建立，确认传输是否成功应在写入后回读。

## 无直接权限时的桥接导入与回读

此处默认使用事件格式。对象属性的 Alterable Values、Alterable Strings 和 Flags 各有对应的格式名。 [对象属性工作流](object-properties.md)

桥接需要 Windows 交互会话和相邻的两个脚本。回读 JSON 写入候选文件所在目录，该目录须可写。

```powershell
powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File "<skill>\scripts\ImportAndVerify.ps1" -Path "<work>\candidate.json"
```

通过会打印 `PASS: clipboard matches ...`。也可按下面的步骤分别运行：

```powershell
# 1) 生成/确认候选 JSON 后导入
powershell.exe -NoProfile -STA -File "<skill>\scripts\ClipboardBridge.ps1" `
  -Mode Import -Path "<work>\candidate.json" -FormatName CF_CNCV25_EVENTS

# 2) 立刻导出（脚本会生成带毫秒时间戳的新文件）
powershell.exe -NoProfile -STA -File "<skill>\scripts\ClipboardBridge.ps1" -Mode Export -OutputDirectory "<work>"

# 3) 比对：导出的 CF_CNCV25_EVENTS 的 Base64/SHA256 应与 candidate.json 完全一致
```

回读通过确认剪贴板里的字节与候选相同。 [Fusion 粘贴与运行验证](event-verification.md)

遇到 `OpenClipboard failed: 5` 或取不到自定义格式时，切换到能访问该剪贴板的 Windows 交互会话。

## 桥接导出

用 `-Mode Export -OutputDirectory "<work>"` 将回读保存到任务目录。无参数时输出到脚本目录。导出文件名使用本机时间到毫秒，内容包含 Id、Name、Storage、Length、SHA256 和 Base64。转换工具会核对记录的长度和哈希。

桥可读取 HGLOBAL 数据。位图、调色板和元文件等句柄格式会被标记为跳过。单载荷上限 128 MiB。

- `CF_UNICODETEXT`（Id 13）给可读文本，但**不能**当可导入事件用。
- `CF_CNCV25_EVENTS` 才是事件二进制。
- `MMF2BEHAVIOR` 是整段行为包装，通常没有文本格式；`verify_events.py` 与
  `ctf_events.py` 都不解析它。

多个文件到达时按时间戳和内容排序、按哈希去重，不要拿旧导出当新结果。

## 桥接写入

- Import 会先清空剪贴板，再只放回 `-FormatName` 指定的格式；可同时指定候选里存在的多个自定义格式；剪贴板已有内容会被替换。
- 数值格式 Id 每次会话可能不同，桥会现场 `RegisterClipboardFormat`，不要硬编码 Id。
- 导入前确保 JSON 的 `Length`/`SHA256`/`Base64` 三者自洽（`ctf_events.py` 的 `save()`
  会自动重算）。
- 写入后提示用户先粘贴。若中途复制了别的内容，再导入候选。

## 粘贴到 Fusion 的提示（减少来回）

- 事件包里的对象按**名字**匹配。包里出现的新对象（例如控制器 Active）要在工程里先建好、
  名字完全一致；没有的话 Fusion 会弹“对象不存在”，在对话框里映射到已有对象。
- 粘贴插入在**当前选中的事件之后**。需要固定位置时，先选中目标位置的前一条事件（或组）。
- 先在目标工程建好需要的对象及其属性。粘贴事件包时，Fusion 会绑定已有对象。
