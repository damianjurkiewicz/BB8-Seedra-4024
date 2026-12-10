<# One-command TwinCAT 3.1.4024 dev/CI setup & preflight wrapper.
   Usage:
     .\tools\tc_setup.ps1                 # install missing deps, fix PATH, gen .sln, verify
     .\tools\tc_setup.ps1 -Check          # read-only CI preflight check
     .\tools\tc_setup.ps1 -VerifyBuild    # also run tc_run.py --fast
#>
param(
  [switch]$Check,
  [switch]$VerifyBuild,
  [switch]$Json
)
$ErrorActionPreference = 'Stop'
$pyArgs = @((Join-Path $PSScriptRoot 'tc_setup.py'))
if ($Check)       { $pyArgs += '--check' }
if ($VerifyBuild) { $pyArgs += '--verify-build' }
if ($Json)        { $pyArgs += '--json' }
& python @pyArgs
exit $LASTEXITCODE
