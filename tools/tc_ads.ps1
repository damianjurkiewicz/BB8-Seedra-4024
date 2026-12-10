# tc_ads.ps1 - minimal ADS helper for the local TwinCAT runtime.
# Uses the Beckhoff ADS .NET API shipped with TwinCAT 3.1.4024.
#
# Usage:
#   tc_ads.ps1 state [-NetId 127.0.0.1.1.1] [-Port 851]
#   tc_ads.ps1 read  -Symbol 'MAIN.Seedra.GantryXYZ._bSimulationMode' [-NetId ...] [-Port ...]
#   tc_ads.ps1 write -Symbol '...' -Value 'True' [-Type BOOL|UDINT|INT|STRING ...] [-NetId ...] [-Port ...]
#   tc_ads.ps1 alias -Name simMode    (resolves alias from .tcdevloop.json -> ads.symbols)
#
# Exit codes: 0 ok, 1 ads error, 2 usage/config error.

[CmdletBinding()]
param(
    [Parameter(Position = 0, Mandatory = $true)]
    [ValidateSet('state', 'read', 'write', 'alias', 'batch-read')]
    [string]$Command,

    [string]$NetId = '127.0.0.1.1.1',
    [int]$Port = 851,
    [string]$Symbol = '',
    [string]$Value = '',
    [string]$Type = '',
    [string]$Name = '',
    [string]$SpecFile = ''
)

$ErrorActionPreference = 'Stop'

$RepoRoot = Split-Path -Parent $PSScriptRoot
$Dll = 'C:\TwinCAT\AdsApi\.NET\v4.0.30319\TwinCAT.Ads.dll'
if (-not (Test-Path $Dll)) {
    # fall back to newer ADS API if present
    $cand = Get-ChildItem 'C:\TwinCAT\AdsApi\.NET' -Recurse -Filter 'TwinCAT.Ads.dll' -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending | Select-Object -First 1
    if ($cand) { $Dll = $cand.FullName } else {
        Write-Error "TwinCAT.Ads.dll not found under C:\TwinCAT\AdsApi"
        exit 1
    }
}
Add-Type -Path $Dll

function Resolve-AliasSymbol {
    param([string]$AliasName)
    $cfgPath = Join-Path $RepoRoot '.tcdevloop.json'
    if (-not (Test-Path $cfgPath)) { return $null }
    $cfg = Get-Content $cfgPath -Raw | ConvertFrom-Json
    $symbols = $cfg.ads.symbols.PSObject.Properties
    foreach ($a in $symbols) {
        if ($a.Name -eq $AliasName) { return $a.Value }
    }
    return $null
}

function New-Client {
    $client = New-Object TwinCAT.Ads.TcAdsClient
    $client.Connect($NetId, $Port)
    return $client
}

# map a PLC type name to a managed .NET type for ReadSymbolByName/WriteSymbol
function Get-ManagedType {
    param([string]$PlcType)
    switch -Regex ($PlcType.ToUpperInvariant()) {
        '^BOOL' { return [bool] }
        '^(UDINT|DWORD|UINT32|DWORD32)' { return [uint32] }
        '^(DINT|INT32)' { return [int32] }
        '^(UINT|WORD|UINT16)' { return [uint16] }
        '^(INT|INT16)' { return [int16] }
        '^(ULINT|LWORD|UINT64)' { return [uint64] }
        '^(LINT|INT64)' { return [int64] }
        '^(BYTE|USINT|UINT8)' { return [byte] }
        '^(SINT|INT8)' { return [sbyte] }
        '^REAL' { return [single] }
        '^LREAL' { return [double] }
        'STRING' { return [string] }
        default { return $null }
    }
}

function Get-PlcType {
    param([object]$Client, [string]$SymbolPath)
    try {
        $info = $Client.ReadSymbolInfo($SymbolPath)
        if ($info -and $info.DataType) { return $info.DataType.Name }
    } catch {}
    return $null
}

function Decode-AdsBytes {
    param([byte[]]$Buf, [int]$Len, [string]$PlcType)
    if ($Len -eq 0) { return "" }
    $mt = if ($PlcType) { Get-ManagedType -PlcType $PlcType } else { $null }
    if ($mt -eq [bool]) {
        return [bool]($Buf[0] -ne 0)
    } elseif ($mt -eq [string]) {
        $nul = [Array]::IndexOf($Buf, [byte]0, 0, $Len)
        $strLen = if ($nul -ge 0) { $nul } else { $Len }
        return [System.Text.Encoding]::UTF8.GetString($Buf, 0, $strLen)
    } elseif ($mt -eq [int16]) {
        return [BitConverter]::ToInt16($Buf, 0)
    } elseif ($mt -eq [int32]) {
        return [BitConverter]::ToInt32($Buf, 0)
    } elseif ($mt -eq [int64]) {
        return [BitConverter]::ToInt64($Buf, 0)
    } elseif ($mt -eq [single]) {
        return [BitConverter]::ToSingle($Buf, 0)
    } elseif ($mt -eq [double]) {
        return [BitConverter]::ToDouble($Buf, 0)
    } else {
        $num = [uint64]0
        for ($i = 0; $i -lt [Math]::Min($Len, 8); $i++) { $num = $num -bor ([uint64]$Buf[$i] -shl (8 * $i)) }
        return $num
    }
}

try {
    switch ($Command) {
        'batch-read' {
            if (-not $SpecFile -or -not (Test-Path $SpecFile)) {
                Write-Output (ConvertTo-Json @{ ok = $false; error = "SpecFile not found: $SpecFile" } -Compress)
                exit 2
            }
            $specs = Get-Content $SpecFile -Raw | ConvertFrom-Json
            if ($specs -isnot [System.Collections.IEnumerable]) { $specs = @($specs) }
            $c = $null
            try {
                $c = New-Client
                $st = $c.ReadState()
                $vals = @{}
                $stream = New-Object TwinCAT.Ads.AdsStream(1024)
                foreach ($item in $specs) {
                    $sym = [string]$item.symbol
                    $key = if ($item.key) { [string]$item.key } else { $sym }
                    $tp  = if ($item.type) { [string]$item.type } else { Get-PlcType -Client $c -SymbolPath $sym }
                    $h = $c.CreateVariableHandle($sym)
                    try {
                        $rb = 0
                        $err = $c.TryRead($h, $stream, 0, 1024, [ref]$rb)
                        if ($err -ne 0) {
                            throw ("ADS read error 0x" + $err.ToString('X') + " on " + $sym)
                        }
                        $buf = New-Object byte[] $rb
                        $stream.Position = 0
                        for ($i = 0; $i -lt $rb; $i++) { $buf[$i] = $stream.ReadByte() }
                        $vals[$key] = Decode-AdsBytes -Buf $buf -Len $rb -PlcType $tp
                    } finally {
                        try { $c.DeleteVariableHandle($h) } catch {}
                    }
                }
                Write-Output (ConvertTo-Json @{
                    ok = $true
                    adsState = [string]$st.AdsState
                    values = $vals
                } -Depth 5 -Compress)
                exit 0
            } catch {
                Write-Output (ConvertTo-Json @{
                    ok = $false
                    error = $_.Exception.Message
                } -Compress)
                exit 1
            } finally {
                if ($c) { try { $c.Dispose() } catch {} }
            }
        }
        'state' {
            $c = New-Client
            $st = $c.ReadState()
            Write-Output ("AdsState={0} DeviceState={1}" -f $st.AdsState, $st.DeviceState)
            $c.Dispose()
            exit 0
        }
        'alias' {
            if (-not $Name) { Write-Error "alias needs -Name"; exit 2 }
            $sym = Resolve-AliasSymbol -AliasName $Name
            if (-not $sym) { Write-Error "unknown alias '$Name' in .tcdevloop.json ads.symbols"; exit 2 }
            Write-Output $sym
            exit 0
        }
        'read' {
            if (-not $Symbol) { $Symbol = Resolve-AliasSymbol -AliasName $Name }
            if (-not $Symbol) { Write-Error "read needs -Symbol or -Name alias"; exit 2 }
            $c = New-Client
            if (-not $Type) { $Type = Get-PlcType -Client $c -SymbolPath $Symbol }
            # read raw bytes via variable handle (TcAdsSymbol is not CLS-compliant,
            # so PowerShell cannot introspect it - handle+TryRead avoids that)
            $h = $c.CreateVariableHandle($Symbol)
            $stream = New-Object TwinCAT.Ads.AdsStream(512)
            $rb = 0
            $err = $c.TryRead($h, $stream, 0, 512, [ref]$rb)
            $c.DeleteVariableHandle($h)
            if ($err -ne 0) { Write-Error ("ADS read error 0x" + $err.ToString('X') + " on $Symbol"); exit 1 }
            $buf = New-Object byte[] $rb
            $stream.Position = 0
            for ($i = 0; $i -lt $rb; $i++) { $buf[$i] = $stream.ReadByte() }
            if ($rb -eq 0) { Write-Output ""; $c.Dispose(); exit 0 }
            if ($Type) {
                Write-Output (Decode-AdsBytes -Buf $buf -Len $rb -PlcType $Type)
            } else {
                # heuristic: 1 byte -> BOOL; <=1 value in byte0 and rest zero -> BOOL;
                # <=4 bytes -> int32 LE; <=8 -> int64 LE; else NUL-terminated UTF8 string
                if ($rb -eq 1) { Write-Output ([bool]($buf[0] -ne 0)) }
                elseif ($rb -le 8) {
                    $allZero = $true
                    for ($i = 1; $i -lt $rb; $i++) { if ($buf[$i] -ne 0) { $allZero = $false } }
                    if ($allZero -and $buf[0] -le 1) { Write-Output ([bool]($buf[0] -ne 0)) }
                    else {
                        $num = [uint64]0
                        for ($i = 0; $i -lt $rb; $i++) { $num = $num -bor ([uint64]$buf[$i] -shl (8 * $i)) }
                        Write-Output $num
                    }
                } else { Write-Output (Decode-AdsBytes -Buf $buf -Len $rb -PlcType 'STRING') }
            }
            $c.Dispose()
            exit 0
        }
        'write' {
            if (-not $Symbol) { $Symbol = Resolve-AliasSymbol -AliasName $Name }
            if (-not $Symbol) { Write-Error "write needs -Symbol or -Name alias"; exit 2 }
            $c = New-Client
            if (-not $Type) { $Type = Get-PlcType -Client $c -SymbolPath $Symbol }
            if (-not $Type) {
                # infer from the value text: true/false -> BOOL, integer -> UDINT, else STRING
                if ($Value -match '^(?i:true|false)$') { $Type = 'BOOL' }
                elseif ($Value -match '^-?\d+$') { $Type = 'UDINT' }
                else { $Type = 'STRING' }
            }
            $mt = Get-ManagedType -PlcType $Type
            if (-not $mt) { Write-Error "cannot map PLC type '$Type' of $Symbol (pass -Type BOOL|UDINT|INT|STRING...)"; exit 2 }
            if ($mt -eq [bool]) {
                $v = [bool]::Parse($Value)
            } elseif ($mt -eq [string]) {
                $v = $Value
            } else {
                $v = [System.Convert]::ChangeType($Value, $mt)
            }
            $c.WriteSymbol($Symbol, $v, $true)
            $c.Dispose()
            Write-Output "OK $Symbol := $Value"
            exit 0
        }
    }
} catch {
    Write-Error ("ADS error: " + $_.Exception.Message)
    exit 1
}
