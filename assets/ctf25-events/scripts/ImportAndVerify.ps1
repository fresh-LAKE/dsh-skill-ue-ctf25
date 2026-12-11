param(
    [Parameter(Mandatory = $true)][string]$Path,
    [string]$Bridge = '',
    [ValidateSet('CF_CNCV25_EVENTS','MMF2VALUES','MMF2STRINGS','MMF2FLAGS')]
    [string]$FormatName = 'CF_CNCV25_EVENTS'
)
# 导入指定格式 -> 立即回读 -> 比对 Base64。
# 通过只表示剪贴板内容与文件一致；Fusion 是否接受仍需粘贴验证。
$ErrorActionPreference = 'Stop'
if (-not $Bridge) { $Bridge = Join-Path $PSScriptRoot 'ClipboardBridge.ps1' }

function Load-ClipboardBase64([string]$file) {
    $doc = Get-Content -LiteralPath $file -Raw -Encoding UTF8 | ConvertFrom-Json
    $entry = @($doc.Formats | Where-Object { $_.Name -ceq $FormatName -and $_.Storage -eq 'HGLOBAL' })
    if ($entry.Count -ne 1) { throw "expected one $FormatName in $file" }
    $bytes = [Convert]::FromBase64String($entry[0].Base64)
    if ($bytes.Length -eq 0 -or $bytes.Length -ne $entry[0].Length) {
        throw "invalid payload length in $file"
    }
    $sha = [Security.Cryptography.SHA256]::Create()
    try { $hash = ([BitConverter]::ToString($sha.ComputeHash($bytes))).Replace('-', '').ToLowerInvariant() }
    finally { $sha.Dispose() }
    if ($hash -ne $entry[0].SHA256) { throw "SHA256 mismatch in $file" }
    return [Convert]::ToBase64String($bytes)
}

$candidate = (Resolve-Path -LiteralPath $Path).Path
$source = Load-ClipboardBase64 $candidate
& powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File $Bridge -Mode Import -Path $candidate -FormatName $FormatName
if ($LASTEXITCODE -ne 0) { throw "import failed ($LASTEXITCODE)" }

$dir = Split-Path -Parent $candidate
$before = @(Get-ChildItem -LiteralPath $dir -Filter 'ctf-clipboard-*.json' -ErrorAction SilentlyContinue | ForEach-Object FullName)
& powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File $Bridge -Mode Export -OutputDirectory $dir | Out-Null
if ($LASTEXITCODE -ne 0) { throw "export failed ($LASTEXITCODE)" }
$newFiles = @(Get-ChildItem -LiteralPath $dir -Filter 'ctf-clipboard-*.json' |
    Where-Object { $before -notcontains $_.FullName })
if ($newFiles.Count -ne 1) { throw "expected exactly one new export, found $($newFiles.Count)" }
$new = $newFiles[0]

$readback = Load-ClipboardBase64 $new.FullName
if ($readback -ne $source) { throw "clipboard payload differs from $Path" }
Write-Host "PASS: clipboard matches $Path ($($new.Name))"
