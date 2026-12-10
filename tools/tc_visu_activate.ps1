<# Build, activate configuration, and restart TwinCAT with all configured tasks
   (including VISU_TASK) enabled, then verify runtime health:
     - synchronous DTE build succeeds (LastBuildInfo = 0)
     - ActivateConfiguration + StartRestartTwinCAT complete cleanly
     - zero PLC page faults (0xc0000005) since start (get_pagefaults.ps1)
     - PLC reaches AdsState = Run (tc_ads.py state)

   Closes the LaunchTcUnit blind spot: LaunchTcUnit disables VISU_TASK during
   test runs, so VISU_TASK runtime crashes (e.g. VisuFbFrameBase.Initialize)
   are only caught by activating the configuration with VISU_TASK enabled.

   Usage:
     powershell -NoProfile -ExecutionPolicy Bypass -File tools/tc_visu_activate.ps1 [-WaitSec 12] [-TimeoutSec 180]
   Exit 0 = build + activate + Run + 0 page faults, 1 = failure.
#>
param(
  [string]$Solution = '',
  [int]$WaitSec = 12,
  [int]$TimeoutSec = 180
)
$ErrorActionPreference = 'Continue'
$repo = Split-Path $PSScriptRoot -Parent
$cfgPath = Join-Path $repo '.tcdevloop.json'
if (Test-Path $cfgPath) {
  $cfg = Get-Content $cfgPath -Raw | ConvertFrom-Json
  if (-not $Solution -and $cfg.solution) { $Solution = Join-Path $repo $cfg.solution }
}
if (-not $Solution) {
  $Solution = (Get-ChildItem $repo -Recurse -Filter '*.sln' | Select-Object -First 1).FullName
}
$Solution = (Resolve-Path $Solution).Path
$since = (Get-Date).ToString('yyyy-MM-ddTHH:mm:ss')
Write-Output "VERIFY-VISU solution: $Solution"
Write-Output "VERIFY-VISU start:    $since"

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
          [Console]::Out.WriteLine("VERIFY-VISU: $Label busy (COM retry $attempt/$MaxAttempts) ...")
        }
        Start-Sleep -Milliseconds $DelayMs
        continue
      }
      throw
    }
  }
}

function Write-DteBuildDiagnostics($dteObj) {
  $errCount = 0
  try {
    Invoke-ComRetry 'View.ErrorList' { $dteObj.ExecuteCommand('View.ErrorList') } -MaxAttempts 5 -DelayMs 500 | Out-Null
    Start-Sleep -Milliseconds 500
    $script:errList = $null
    Invoke-ComRetry 'ErrorList.ErrorItems' { $script:errList = $dteObj.ToolWindows.ErrorList.ErrorItems } -MaxAttempts 5 -DelayMs 500 | Out-Null
    if ($null -ne $script:errList) {
      $errCount = $script:errList.Count
      Write-Output ('VERIFY-VISU: ErrorList items=' + $errCount)
      for ($i = 1; $i -le $errCount; $i++) {
        $it = $script:errList.Item($i)
        Write-Output ("  [lvl=$($it.ErrorLevel)] $($it.Project) $($it.FileName):$($it.Line) $($it.Description)")
      }
    }
  } catch {
    Write-Output ('VERIFY-VISU: ErrorList read failed: ' + $_.Exception.Message)
  }
  if ($errCount -eq 0) {
    try {
      $ow = $dteObj.ToolWindows.OutputWindow
      for ($p = 1; $p -le $ow.OutputWindowPanes.Count; $p++) {
        $pane = $ow.OutputWindowPanes.Item($p)
        $doc = $pane.TextDocument
        $txt = $doc.StartPoint.CreateEditPoint().GetText($doc.EndPoint)
        if ($txt -and $txt.Trim().Length -gt 0) {
          Write-Output ('VERIFY-VISU: OutputPane [' + $pane.Name + ']:')
          $txt.Trim() -split "`r?`n" | Select-Object -Last 60 | ForEach-Object { Write-Output ('  ' + $_) }
        }
      }
    } catch {}
  }
}

$dte = $null
try {
  $dte = New-Object -ComObject TcXaeShell.DTE.15.0
} catch {
  Write-Output ('VERIFY-VISU: FAIL (cannot create TcXaeShell.DTE.15.0: ' + $_.Exception.Message + ')')
  exit 1
}
if ($null -eq $dte) {
  Write-Output 'VERIFY-VISU: FAIL (TcXaeShell.DTE.15.0 returned null)'
  exit 1
}

$sol = $null
try {
  try { Invoke-ComRetry 'SuppressUI' { $dte.SuppressUI = $true } -MaxAttempts 5 -DelayMs 500 | Out-Null } catch {}
  try { $dte.MainWindow.Visible = $false } catch {}

  $script:solObj = $null
  Invoke-ComRetry 'Solution' {
    $script:solObj = $dte.Solution
    if ($null -eq $script:solObj) {
      throw (New-Object System.Runtime.InteropServices.COMException('RPC_E_CALL_REJECTED', [int]-2147418111))
    }
  } | Out-Null
  $sol = $script:solObj

  Invoke-ComRetry 'Solution.Open' { $sol.Open($Solution) } | Out-Null
  $openSw = [Diagnostics.Stopwatch]::StartNew()
  while ($openSw.Elapsed.TotalSeconds -lt 40) {
    try {
      if ($sol.IsOpen -and $sol.Projects.Count -gt 0) { break }
    } catch {}
    Start-Sleep -Milliseconds 500
  }
  Write-Output 'VERIFY-VISU: solution opened, running synchronous Build($true) ...'

  $buildSw = [Diagnostics.Stopwatch]::StartNew()
  Invoke-ComRetry 'SolutionBuild.Build' { $sol.SolutionBuild.Build($true) } -MaxAttempts 15 -DelayMs 2000 | Out-Null
  Start-Sleep -Seconds 3

  $bi = -1
  while ($buildSw.Elapsed.TotalSeconds -lt $TimeoutSec) {
    try {
      $v = $sol.SolutionBuild.LastBuildInfo
      if ($null -ne $v -and "$v" -match '^\d+$') { $bi = [int]$v; break }
    } catch {}
    Start-Sleep -Milliseconds 1500
  }
  Write-Output ('VERIFY-VISU: build finished in ' + [int]$buildSw.Elapsed.TotalSeconds + 's, LastBuildInfo=' + $bi)
  if ($bi -ne 0) {
    Write-DteBuildDiagnostics $dte
    Write-Output ('VERIFY-VISU: FAIL (build errors=' + $bi + ')')
    exit 1
  }

  # Locate TwinCAT System Manager object on the solution's TwinCAT project
  $sm = $null
  $projCount = Invoke-ComRetry 'Projects.Count' { $sol.Projects.Count } -MaxAttempts 10 -DelayMs 1000
  for ($idx = 1; $idx -le $projCount; $idx++) {
    try {
      $p = Invoke-ComRetry ("Projects.Item($idx)") { $sol.Projects.Item($idx) } -MaxAttempts 10 -DelayMs 1000
      $obj = Invoke-ComRetry ("Project($idx).Object") { $p.Object } -MaxAttempts 10 -DelayMs 1000
      if ($null -ne $obj) {
        $sm = $obj
        break
      }
    } catch {}
  }
  if ($null -eq $sm) {
    Write-Output 'VERIFY-VISU: FAIL (could not locate TwinCAT SysManager project object)'
    exit 1
  }

  Invoke-ComRetry 'ActivateConfiguration' { $sm.ActivateConfiguration() } -MaxAttempts 15 -DelayMs 1500 | Out-Null
  Write-Output 'VERIFY-VISU: ActivateConfiguration OK'
  Start-Sleep -Seconds 2
  Invoke-ComRetry 'StartRestartTwinCAT' { $sm.StartRestartTwinCAT() } -MaxAttempts 15 -DelayMs 1500 | Out-Null
  Write-Output 'VERIFY-VISU: StartRestartTwinCAT OK'
} catch {
  Write-Output ('VERIFY-VISU: FAIL (' + $_.Exception.Message + ')')
  exit 1
} finally {
  if ($null -ne $sol) {
    try { Invoke-ComRetry 'Solution.Close' { $sol.Close($false) } -MaxAttempts 5 -DelayMs 500 | Out-Null } catch {}
  }
  if ($null -ne $dte) {
    try { Invoke-ComRetry 'DTE.Quit' { $dte.Quit() } -MaxAttempts 5 -DelayMs 500 | Out-Null } catch {}
  }
}

Write-Output "VERIFY-VISU: waiting ${WaitSec}s for TwinCAT + VISU_TASK startup ..."
Start-Sleep -Seconds $WaitSec

$pfScript = Join-Path $PSScriptRoot 'get_pagefaults.ps1'
$pfOut = (& powershell -NoProfile -ExecutionPolicy Bypass -File $pfScript -Since $since 2>&1)
$pfOut | ForEach-Object { Write-Output $_ }
$pfText = ($pfOut | Out-String)
$pfOk = ($pfText -match 'PAGEFAULTS:\s*none')

$adsScript = Join-Path $PSScriptRoot 'tc_ads.py'
$adsOut = (& python $adsScript state 2>&1)
$adsExit = $LASTEXITCODE
$adsOut | ForEach-Object { Write-Output $_ }
$adsText = ($adsOut | Out-String)
$adsOk = ($adsExit -eq 0) -and ($adsText -match 'AdsState\s*=\s*Run')

if (-not $pfOk) {
  Write-Output 'VERIFY-VISU: FAIL (PLC page fault detected after activation with VISU_TASK enabled)'
  exit 1
}
if (-not $adsOk) {
  Write-Output 'VERIFY-VISU: FAIL (PLC did not reach AdsState=Run after activation)'
  exit 1
}
Write-Output 'VERIFY-VISU: PASS (build=0, AdsState=Run, PAGEFAULTS=none)'
exit 0
