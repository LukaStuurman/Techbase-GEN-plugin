<#
Execute the bundled station-opening function with simulated GUI boundaries.
No desktop input, clipboard, OCR engine or live LOVION session is used.
The PowerShell parser also checks the complete bundled source for syntax errors.
#>
param(
    [string]$SourcePath = (Join-Path $PSScriptRoot 'assets/lovion/LovionCoordinateTool.Gui.ps1')
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$tokens = $null
$parseErrors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile($SourcePath, [ref]$tokens, [ref]$parseErrors)
if ($parseErrors.Count) { throw ($parseErrors | Out-String) }
$definition = $ast.Find({
    param($node)
    $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and
        $node.Name -eq 'Open-LovionConnectionsForStation'
}, $true)
if ($null -eq $definition) { throw 'Station-opening function missing.' }
. ([scriptblock]::Create($definition.Extent.Text))

# Only the external GUI boundaries are simulated. The production function
# above is evaluated unchanged, including its query and export checks.
Add-Type @'
using System.Collections.Generic;
public static class LovionBatchInput {
    public static List<string> Trace = new List<string>();
    public static string LastTyped = "";
    public static bool TypeSucceeded = true;
    public static void Chord(int modifier, int key) { Trace.Add("select-input"); }
    public static bool TypeUnicodeText(string text) {
        LastTyped = text;
        Trace.Add("type:" + text);
        return TypeSucceeded;
    }
}
'@
$script:StationNumber = '001.020'
$script:Flags = @{}
$script:Passed = 0
function Reset-Fixture {
    [LovionBatchInput]::Trace.Clear()
    [LovionBatchInput]::LastTyped = ''
    [LovionBatchInput]::TypeSucceeded = $true
    $script:Flags = @{CancelAfterInput=$false; MissingStart=$false; MissingQuery=$false; MissingConnections=$false}
}
function Set-LovionBatchStatus { param($Message) }
function Write-LovionBatchLog { param($Message) }
function Start-Sleep {
    param([int]$Milliseconds, [int]$Seconds)
    [LovionBatchInput]::Trace.Add('wait:' + ($Milliseconds + 1000 * $Seconds))
}
function Assert-LovionAutomationNotCancelled {
    if ($script:Flags.CancelAfterInput -and [LovionBatchInput]::LastTyped) { throw 'cancelled-after-input' }
}
function Wait-LovionScreenPattern {
    param($Pattern, $TimeoutSeconds, $Description)
    [LovionBatchInput]::Trace.Add('screen:' + $Description)
    # Reproduce the reported failure: correct typing, unavailable number OCR.
    if ($Pattern -eq [regex]::Escape($script:StationNumber)) { return $null }
    if ($script:Flags.MissingStart -and $Pattern.StartsWith('LS')) { return $null }
    return [pscustomobject]@{rawText='visible-window'}
}
function Invoke-LovionStationClick {
    param($X, $Y, $WaitMilliseconds, $Description)
    [LovionBatchInput]::Trace.Add('click:' + $Description)
}
function Invoke-LovionStationOcrClick {
    param($TargetText, $Description, $TimeoutSeconds, $MinXRatio, $MaxXRatio, $MinYRatio, $MaxYRatio,
          $FallbackRecordedX, $FallbackRecordedY, $FallbackAfterSeconds, $AfterClickMilliseconds)
    [LovionBatchInput]::Trace.Add('navigate:' + $TargetText)
}
function Get-LovionScreenCounters {
    param([switch]$FullWindow)
    return [pscustomobject]@{rawText='before-query'}
}
function Wait-LovionInitialStationQueryResults {
    param($PreviousRawText, $TimeoutSeconds)
    if ($PreviousRawText -ne 'before-query') { throw 'Previous query state lost.' }
    if ($script:Flags.MissingQuery) { return $null }
    return [pscustomobject]@{loaded=1; filtered=1; rawText='new-query-results'}
}
function Wait-LovionTransformerMetadata {
    param($TransformerIndex)
    return [pscustomobject]@{Status='in bedrijf'; AssetId='trafo-1'; IsPlanned=$false}
}
function Invoke-LovionStationViewClick { param($TimeoutSeconds) }
function Invoke-LovionStationMapSelection {
    param($StationNumber)
    return [pscustomobject]@{Selected=$true; ManualRequired=$false}
}
function Wait-LovionConnectionsTable {
    param($TimeoutSeconds)
    if ($script:Flags.MissingConnections) { return $null }
    return [pscustomobject]@{loaded=2; filtered=2}
}
function Assert-True {
    param($Value, [string]$Message)
    if (-not $Value) { throw $Message }
}
function Invoke-TestStation {
    Open-LovionConnectionsForStation -StationNumber $script:StationNumber -StationIndex 1 -StationCount 1
}
function Assert-Throws {
    param([string]$Expected)
    $message = ''
    try { Invoke-TestStation | Out-Null } catch { $message = $_.Exception.Message }
    Assert-True ($message -match $Expected) ('Expected failure ' + $Expected + ', got: ' + $message)
}
function Test-Case {
    param([string]$Name, [scriptblock]$Body)
    Reset-Fixture
    & $Body
    $script:Passed++
    Write-Output ('PASS ' + $Name)
}

Test-Case 'Unreadable station text continues to query and verified export' {
    $result = Invoke-TestStation
    Assert-True ($result.Selected -and $result.ConnectionCount -eq 2) 'Expected verified connection export.'
    Assert-True ([LovionBatchInput]::LastTyped -eq '001.020') 'Station identifier must retain leading zeroes.'
    $trace = [LovionBatchInput]::Trace
    $typed = $trace.IndexOf('type:001.020')
    $explore = $trace.IndexOf('navigate:EXPLORE')
    Assert-True ($typed -ge 0 -and $explore -gt $typed) 'Expected navigation after typing.'
    $settled = @($trace[($typed + 1)..($explore - 1)] | Where-Object { $_ -match '^wait:[1-9][0-9]*$' })
    Assert-True ($settled.Count -gt 0) 'Keep a normal input-settling pause.'
    Assert-True ($trace.Contains('navigate:Start query') -and $trace.Contains('navigate:Exporteren')) 'Query/export not reached.'
}
Test-Case 'Native typing failure still stops before querying' {
    [LovionBatchInput]::TypeSucceeded = $false
    Assert-Throws 'kon niet in Lovion worden ingevoerd'
    Assert-True (-not [LovionBatchInput]::Trace.Contains('navigate:Start query')) 'Must not query after input failure.'
}
Test-Case 'Cancellation after typing still stops' {
    $script:Flags.CancelAfterInput = $true
    Assert-Throws 'cancelled-after-input'
    Assert-True (-not [LovionBatchInput]::Trace.Contains('navigate:Start query')) 'Must not query after cancellation.'
}
Test-Case 'Missing initial window still stops before typing' {
    $script:Flags.MissingStart = $true
    Assert-Throws 'startlijst LS Stroomtransformatorgroep is niet zichtbaar'
    Assert-True (-not [LovionBatchInput]::LastTyped) 'Must not type into an unknown window.'
}
Test-Case 'Unreadable query results still stop before opening' {
    $script:Flags.MissingQuery = $true
    Assert-Throws 'zoekresultaten.*niet betrouwbaar worden gelezen'
    Assert-True (-not [LovionBatchInput]::Trace.Contains('navigate:Open')) 'Must not open unverified query results.'
}
Test-Case 'Missing connections table still prevents an export result' {
    $script:Flags.MissingConnections = $true
    Assert-Throws 'LS-aansluitingenlijst.*werd niet herkend'
}
Write-Output ("LOVION_STATION_ENTRY_TEST_OK ({0} simulated GUI regressions; PowerShell AST syntax verified)" -f $script:Passed)
