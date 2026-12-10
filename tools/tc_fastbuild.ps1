<# Compile-only build of the TwinCAT solution via the XAE shell (DTE COM).
   No TwinCAT system restart, no boot activation, no TcUnit run - the fast
   inner loop while coding. Full verification still goes through tc_run.py.

   Signals used (probed on TcXaeShell.DTE.15.0 / 4024.65):
     - BB-Seedra-4024/PLC/_CompileInfo/*.compileinfo mtime changes when the
       PLC project actually compiled (PLC.tmc is NOT rewritten by a plain build)
     - SolutionBuild.LastBuildInfo = number of build errors of the last build
       (0 on the clean tree, 2 with one injected ST error); readable only
       after the build has settled - so we poll it but only trust two
       consecutive equal non-zero readings, and always re-read at the end.

   Usage:
     powershell -NoProfile -ExecutionPolicy Bypass -File tools/tc_fastbuild.ps1 [-TimeoutSec 200]
   Exit 0 = compiled with 0 errors (or up-to-date), 1 = build errors / failure.
   On FAIL run: python tools/tc_run.py   to get the full log with error text.
#>
param(
  [string]$Solution = '',
  [string]$PlcDir = '',
  [int]$TimeoutSec = 200
)
$ErrorActionPreference = 'Continue'
$repo = Split-Path $PSScriptRoot -Parent
# config-driven defaults from .tcdevloop.json (per-project, no hardcoding)
$cfgPath = Join-Path $repo '.tcdevloop.json'
if (Test-Path $cfgPath) {
  $cfg = Get-Content $cfgPath -Raw | ConvertFrom-Json
  if (-not $Solution -and $cfg.solution) { $Solution = Join-Path $repo $cfg.solution }
  if (-not $PlcDir -and $cfg.plcDir) { $PlcDir = Join-Path $repo $cfg.plcDir }
}
if (-not $Solution) { $Solution = (Get-ChildItem $repo -Recurse -Filter '*.sln' | Select-Object -First 1).FullName }
if (-not $PlcDir) { $PlcDir = Split-Path ((Get-ChildItem $repo -Recurse -Filter '*.plcproj' | Select-Object -First 1).FullName) }
$Solution = (Resolve-Path $Solution).Path
$ciDir = Join-Path $PlcDir '_CompileInfo'
Write-Output "FASTBUILD solution: $Solution"
Write-Output "FASTBUILD plcDir:   $PlcDir"

function Get-BuildStamp {
  if (Test-Path $ciDir) { (Get-ChildItem $ciDir -File | Measure-Object -Property LastWriteTimeUtc -Maximum).Maximum }
  else { [DateTime]::MinValue }
}
function Get-LastBuildInfo {
  try {
    $v = $sol.SolutionBuild.LastBuildInfo
    if ($null -ne $v -and "$v" -match '^\d+$') { return [int]$v }
  } catch {}
  return -1   # unreadable
}

function Test-ComRetryable([Exception]$ex) {
  $msg = "$($ex.Message) $($ex.InnerException.Message)"
  return ($msg -match '0x80010001|0x8001010A|RPC_E_CALL_REJECTED|RPC_E_SERVERCALL_RETRYLATER|Call was rejected by callee')
}
function Invoke-ComRetry([string]$Label, [scriptblock]$Action, [int]$MaxAttempts = 20, [int]$DelayMs = 1500) {
  for ($attempt = 1; $attempt -le $MaxAttempts; $attempt++) {
    try {
      return (& $Action)
    } catch {
      if ((Test-ComRetryable $_.Exception) -and ($attempt -lt $MaxAttempts)) {
        if ($attempt -eq 1 -or ($attempt % 5 -eq 0)) {
          [Console]::Out.WriteLine("FASTBUILD: $Label busy (COM retry $attempt/$MaxAttempts) ...")
        }
        Start-Sleep -Milliseconds $DelayMs
        continue
      }
      throw
    }
  }
}

$dte = $null
try {
  $dte = New-Object -ComObject TcXaeShell.DTE.15.0
} catch {
  Write-Output ('FASTBUILD: FAIL (cannot create TcXaeShell.DTE.15.0: ' + $_.Exception.Message + ')')
  exit 1
}
if ($null -eq $dte) {
  Write-Output 'FASTBUILD: FAIL (TcXaeShell.DTE.15.0 returned null)'
  exit 1
}
try { Invoke-ComRetry 'SuppressUI' { $dte.SuppressUI = $true } -MaxAttempts 5 -DelayMs 500 | Out-Null } catch {}
try { $dte.MainWindow.Visible = $false } catch {}
$script:sol = $null
Invoke-ComRetry 'Solution' {
  $script:sol = $dte.Solution
  if ($null -eq $script:sol) { throw (New-Object System.Runtime.InteropServices.COMException('RPC_E_CALL_REJECTED', [int]-2147418111)) }
} | Out-Null
$sol = $script:sol
Invoke-ComRetry 'Solution.Open' { $sol.Open($Solution) } | Out-Null

# Wait briefly for solution/projects to finish loading before issuing Build
$openSw = [Diagnostics.Stopwatch]::StartNew()
while ($openSw.Elapsed.TotalSeconds -lt 30) {
  try {
    if ($sol.IsOpen -and $sol.Projects.Count -gt 0) { break }
  } catch {}
  Start-Sleep -Milliseconds 500
}
Write-Output 'FASTBUILD: solution opened, Build.BuildSolution ...'

$stampBefore = Get-BuildStamp
$sw = [Diagnostics.Stopwatch]::StartNew()
$cmdOk = $true
try {
  Invoke-ComRetry 'Build.BuildSolution' { $dte.ExecuteCommand('Build.BuildSolution') } | Out-Null
} catch {
  $cmdOk = $false
  Write-Output ('FASTBUILD: ExecuteCommand FAILED: ' + $_.Exception.Message)
}

if (-not $cmdOk) {
  try { Invoke-ComRetry 'Solution.Close' { $sol.Close($false) } -MaxAttempts 3 -DelayMs 500 | Out-Null } catch {}
  try { Invoke-ComRetry 'DTE.Quit' { $dte.Quit() } -MaxAttempts 3 -DelayMs 500 | Out-Null } catch {}
  Write-Output 'FASTBUILD: FAIL (build command rejected)'
  exit 1
}

$stampAfter = $stampBefore
$errReads = 0
$lastErr = 0
while ($sw.Elapsed.TotalSeconds -lt $TimeoutSec) {
  Start-Sleep -Seconds 3
  $stampAfter = Get-BuildStamp
  $li = Get-LastBuildInfo
  if ($li -ge 0) {
    if ($li -gt 0) { $errReads++ } else { $errReads = 0 }
    $lastErr = $li
  }
  if ($stampAfter -ne $stampBefore) { break }          # build finished and compiled
  if ($errReads -ge 2) { break }                        # stable non-zero error count
}
# final settled read
Start-Sleep -Seconds 3
$li = Get-LastBuildInfo
if ($li -ge 0) { $lastErr = $li }
$ran = ($stampAfter -ne $stampBefore)
Write-Output ('FASTBUILD: ' + [int]$sw.Elapsed.TotalSeconds + 's, compiled=' + $ran + ', LastBuildInfo=' + $lastErr)

if ($lastErr -gt 0) {
  $cnt = 0
  try {
    Invoke-ComRetry 'View.ErrorList' { $dte.ExecuteCommand('View.ErrorList') } -MaxAttempts 5 -DelayMs 500 | Out-Null
    Start-Sleep -Milliseconds 500
    $script:errList = $null
    Invoke-ComRetry 'ErrorList.ErrorItems' { $script:errList = $dte.ToolWindows.ErrorList.ErrorItems } -MaxAttempts 5 -DelayMs 500 | Out-Null
    $errList = $script:errList
    $cnt = $errList.Count
    Write-Output ('FASTBUILD: ErrorList items=' + $cnt)
    for ($i = 1; $i -le $cnt; $i++) {
      $it = $errList.Item($i)
      Write-Output ("  [lvl=$($it.ErrorLevel)] $($it.Project) $($it.FileName):$($it.Line) $($it.Description)")
    }
  } catch {
    Write-Output ('FASTBUILD: ErrorList read failed: ' + $_.Exception.Message)
  }
  if ($cnt -eq 0) {
    try {
      $ow = $dte.ToolWindows.OutputWindow
      for ($p = 1; $p -le $ow.OutputWindowPanes.Count; $p++) {
        $pane = $ow.OutputWindowPanes.Item($p)
        $doc = $pane.TextDocument
        $txt = $doc.StartPoint.CreateEditPoint().GetText($doc.EndPoint)
        if ($txt -and $txt.Trim().Length -gt 0) {
          Write-Output ('FASTBUILD: OutputPane [' + $pane.Name + ']:')
          $txt.Trim() -split "`r?`n" | Select-Object -Last 60 | ForEach-Object { Write-Output ('  ' + $_) }
        }
      }
    } catch {
      Write-Output ('FASTBUILD: OutputWindow read failed: ' + $_.Exception.Message)
    }
  }
}

try { Invoke-ComRetry 'Solution.Close' { $sol.Close($false) } -MaxAttempts 5 -DelayMs 500 | Out-Null } catch {}
try { Invoke-ComRetry 'DTE.Quit' { $dte.Quit() } -MaxAttempts 5 -DelayMs 500 | Out-Null } catch {}

if ($lastErr -gt 0) {
  Write-Output ('FASTBUILD: FAIL (build errors=' + $lastErr + '). Details: python tools/tc_run.py')
  exit 1
}
Write-Output ('FASTBUILD: PASS (errors=0, build ' + ($(if ($ran) { 'compiled' } else { 'up-to-date' })) + ')')
exit 0
