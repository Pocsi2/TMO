param([string]$OutputPath)
$ErrorActionPreference = "Stop"
$env:PYTHONPATH = (Resolve-Path "src").Path
$handleFile = Join-Path $env:TEMP ("tmo-uia-" + [guid]::NewGuid() + ".txt")
$process = Start-Process -FilePath (Get-Command python).Source -ArgumentList @("scripts/tmo_uia_probe_host.py",$handleFile) -WindowStyle Hidden -PassThru
try {
    for ($i=0; $i -lt 75 -and !(Test-Path -LiteralPath $handleFile); $i++) { Start-Sleep -Milliseconds 200 }
    if (!(Test-Path -LiteralPath $handleFile)) { throw "UIA host unavailable" }
    Add-Type -AssemblyName UIAutomationClient
    Add-Type -AssemblyName UIAutomationTypes
    $handle = [IntPtr]([long](Get-Content -LiteralPath $handleFile))
    $root = [System.Windows.Automation.AutomationElement]::FromHandle($handle)
    $elements = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants,[System.Windows.Automation.Condition]::TrueCondition)
    $names = @()
    foreach ($element in $elements) {
        try { if ($element.Current.Name) { $names += $element.Current.Name } } catch {}
    }
    foreach ($required in @("Workspace navigation","Public URL","Target UTC","Authorize physical capture","Create projection")) {
        if ($names -notcontains $required) { throw "Missing UIA name: $required" }
    }
    @{status="PASS"; checked_at_utc=[DateTime]::UtcNow.ToString("o"); element_count=$elements.Count;
      scope="Windows UI Automation capture request page accessible names"; names=$names;
      limitation="Narrator speech and full keyboard traversal require interactive verification"} |
        ConvertTo-Json -Depth 4 | Set-Content -Encoding utf8 -LiteralPath $OutputPath
} finally {
    $process.WaitForExit()
    if (Test-Path -LiteralPath $handleFile) { Remove-Item -LiteralPath $handleFile }
}
