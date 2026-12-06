# Starts EMILY on Windows without Docker: tts, stt and app as hidden background processes,
# waits until all three are healthy and opens the child page in the browser.
#
#   powershell -ExecutionPolicy Bypass -File windows\starten.ps1 [-OhneBrowser]
param([switch]$OhneBrowser)

. (Join-Path $PSScriptRoot 'emily.ps1')

$werte = Lies-Einstellungen
foreach ($d in $Dienste) {
    if (-not (Test-Path (Python-Exe $d))) { throw 'EMILY ist noch nicht installiert. Bitte zuerst windows\EMILY-installieren.cmd ausführen.' }
}
if (Test-Path $ProzessDatei) {
    & (Join-Path $PSScriptRoot 'beenden.ps1') -Leise
}
New-Item -ItemType Directory -Force -Path $Logs | Out-Null
foreach ($d in $Dienste) {
    $port = [int](Dienst-Port $werte $d.Name)
    $belegt = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($belegt) {
        $wer = (Get-Process -Id $belegt.OwningProcess -ErrorAction SilentlyContinue).ProcessName
        $name = if ($d.Name -eq 'app') { 'APP_PORT' } elseif ($d.Name -eq 'stt') { 'STT_PORT' } else { 'TTS_PORT' }
        throw "Port $port ist schon belegt (von $wer). Bitte in $EnvDatei einen anderen $name eintragen."
    }
}

$prozesse = @{}
foreach ($d in $Dienste) {
    Setze-Umgebung $werte $d
    $port = Dienst-Port $werte $d.Name
    # The app is reachable from this computer by default (APP_BIND=127.0.0.1); stt and tts always only here.
    $bind = if ($d.Name -eq 'app') { $werte['APP_BIND'] } else { '127.0.0.1' }
    $ziel = if ($d.Name -eq 'app') { 'emily.main:app' } else { 'server:app' }
    $argumente = @('-m', 'uvicorn', $ziel, '--host', $bind, '--port', $port, '--no-server-header')
    if ($d.Name -ne 'app') { $argumente += '--no-access-log' }
    $p = Start-Process -FilePath (Python-Exe $d) -ArgumentList $argumente -WorkingDirectory $d.Ordner `
        -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $Logs "$($d.Name).log") -RedirectStandardError (Join-Path $Logs "$($d.Name).err.log")
    $prozesse[$d.Name] = $p.Id
    Write-Host "$($d.Name) gestartet (Port $port)"
}
$prozesse | ConvertTo-Json | Set-Content -Path $ProzessDatei -Encoding UTF8

# Loading the speech models takes a while on the first start.
Write-Host 'Warte, bis alle Dienste bereit sind ...'
$frist = (Get-Date).AddMinutes(5)
foreach ($d in $Dienste) {
    $url = Dienst-Url $werte $d.Name
    $bereit = $false
    while (-not $bereit -and (Get-Date) -lt $frist) {
        if (-not (Get-Process -Id $prozesse[$d.Name] -ErrorAction SilentlyContinue)) {
            throw "$($d.Name) wurde beendet. Details: $(Join-Path $Logs "$($d.Name).err.log")"
        }
        try {
            $r = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 2
            $bereit = ($r.StatusCode -eq 200) -and ($r.Content -notmatch '"ok":\s*false')
        } catch { }
        if (-not $bereit) { Start-Sleep -Seconds 1 }
    }
    if (-not $bereit) { throw "$($d.Name) ist nach 5 Minuten nicht bereit. Details: $(Join-Path $Logs "$($d.Name).err.log")" }
    Write-Host "$($d.Name) bereit"
}

$adresse = "http://localhost:$($werte['APP_PORT'])/emily/"
Write-Host "`nEMILY läuft: $adresse"
Write-Host "Elternbereich: $($adresse)eltern"
Write-Host 'Beenden mit windows\EMILY-beenden.cmd'
if (-not $OhneBrowser) { Start-Process $adresse }
