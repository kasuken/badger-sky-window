param(
    [Parameter(Mandatory)] [string] $Config,   # python file with the CONFIG block values
    [string] $Out = "$PSScriptRoot\shots",
    [int] $Timeout = 120,
    [switch] $Swap,
    [string] $Port = "COM6"
)
$ErrorActionPreference = "Stop"
$template = Get-Content "$PSScriptRoot\harness_template.py" -Raw
$cfg = Get-Content $Config -Raw
$pattern = "(?s)# ---- CONFIG.*?# ---- END CONFIG ----"
$script = [regex]::Replace($template, $pattern, [System.Text.RegularExpressions.MatchEvaluator]{ param($m) "# ---- CONFIG ----`n$cfg`n# ---- END CONFIG ----" })
$tmp = Join-Path $env:TEMP "badge_harness_run.py"
Set-Content -Path $tmp -Value $script -Encoding UTF8
$log = Join-Path $env:TEMP "badge_harness_log.txt"
$job = Start-Job { param($p, $port) uvx --from mpremote mpremote connect $port resume run $p 2>&1 } -ArgumentList $tmp, $Port
if (-not (Wait-Job $job -Timeout $Timeout)) { Stop-Job $job; "TIMEOUT" }
Receive-Job $job | Out-File -FilePath $log -Encoding utf8
$swapArg = if ($Swap) { "swap" } else { "" }
uv run --quiet --with pillow python "$PSScriptRoot\decode.py" $log $Out $swapArg
