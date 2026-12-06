# Stops the EMILY processes started by starten.ps1. Running sessions get no closing Lernstand
# entry, just like "docker compose down" (the app writes it when a session times out).
#
#   powershell -ExecutionPolicy Bypass -File windows\beenden.ps1
param([switch]$Leise)

. (Join-Path $PSScriptRoot 'emily.ps1')

if (-not (Test-Path $ProzessDatei)) {
    if (-not $Leise) { Write-Host 'EMILY läuft nicht (keine Prozessliste).' }
    return
}
$prozesse = Get-Content -Path $ProzessDatei -Raw -Encoding UTF8 | ConvertFrom-Json
foreach ($eintrag in $prozesse.PSObject.Properties) {
    $p = Get-Process -Id $eintrag.Value -ErrorAction SilentlyContinue
    # only stop it if it is still our Python process (the id may have been reused)
    if ($p -and $p.ProcessName -like 'python*') {
        # with the whole tree: python.exe of a virtual environment starts the real interpreter as a child
        & taskkill.exe /PID $p.Id /T /F | Out-Null
        if (-not $Leise) { Write-Host "$($eintrag.Name) beendet" }
    }
}
Remove-Item -Path $ProzessDatei -Force
