# Installs EMILY on Windows without Docker: Python 3.13 (via winget, if missing), one virtual
# environment per service, the speech models and the settings file. Nothing else is needed:
# audio is decoded by PyAV, which brings its own FFmpeg libraries.
# Safe to run again, e.g. after an update: existing data, models and settings stay.
#
#   powershell -ExecutionPolicy Bypass -File windows\installieren.ps1
param([switch]$OhneModelle)

. (Join-Path $PSScriptRoot 'emily.ps1')

function Schritt($text) { Write-Host "`n== $text" -ForegroundColor Cyan }

function Finde-Python313 {
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) {
        $pfad = & py -3.13 -c "import sys; print(sys.executable)" 2>$null
        if ($LASTEXITCODE -eq 0 -and $pfad) { return $pfad.Trim() }
    }
    $ausPfad = Get-Command python -ErrorAction SilentlyContinue  # e.g. GitHub Actions (setup-python)
    if ($ausPfad) {
        $pfad = & $ausPfad.Source -c "import sys; print(sys.executable if sys.version_info[:2] == (3, 13) else '')" 2>$null
        if ($LASTEXITCODE -eq 0 -and $pfad) { return $pfad.Trim() }
    }
    $kandidat = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\python.exe'
    if (Test-Path $kandidat) { return $kandidat }
    return $null
}

function Winget-Installiere($id, $wozu) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        throw "$wozu fehlt, und winget ist nicht vorhanden. Bitte $wozu von Hand installieren und das Skript erneut starten."
    }
    Write-Host "Installiere $wozu mit winget ($id) ..."
    & winget install --id $id --exact --silent --scope user --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE -ne 0) { throw "winget konnte $wozu nicht installieren (Fehlercode $LASTEXITCODE)." }
}

Schritt 'Python 3.13'
$python = Finde-Python313
if (-not $python) {
    Winget-Installiere 'Python.Python.3.13' 'Python 3.13'
    $python = Finde-Python313
    if (-not $python) { throw 'Python 3.13 wurde installiert, aber nicht gefunden. Bitte ein neues Fenster öffnen und erneut starten.' }
}
Write-Host "Python: $python"

Schritt 'Ordner und Einstellungen'
foreach ($o in @($Basis, $Daten, $Modelle, $Logs)) { New-Item -ItemType Directory -Force -Path $o | Out-Null }
if (-not (Test-Path $EnvDatei)) {
    Copy-Item -Path (Join-Path $Projekt '.env.example') -Destination $EnvDatei
    Write-Host "Einstellungen angelegt: $EnvDatei"
} else {
    Write-Host "Einstellungen vorhanden: $EnvDatei"
}
$werte = Lies-Einstellungen

foreach ($d in $Dienste) {
    Schritt "Python-Umgebung für $($d.Name)"
    if (-not (Test-Path (Python-Exe $d))) { & $python -m venv $d.Venv }
    $pip = Python-Exe $d
    & $pip -m pip install --quiet --disable-pip-version-check --upgrade pip
    # The same pinned files as the Docker images. Without --no-deps, so Windows-only extras
    # (e.g. colorama for click) are added.
    & $pip -m pip install --quiet --disable-pip-version-check -r (Join-Path $d.Ordner 'requirements.txt')
    if ($LASTEXITCODE -ne 0) { throw "Installation der Pakete für $($d.Name) fehlgeschlagen." }
}

Schritt 'Version'
$app = $Dienste | Where-Object { $_.Name -eq 'app' }
$git = Join-Path $Projekt '.git'
$versionDatei = Join-Path $app.Ordner 'version.json'
if (Test-Path $git) {
    # like the Docker build: commit, branch, tag and date from the .git folder
    Push-Location $app.Ordner
    try { & (Python-Exe $app) -m emily.version $git $versionDatei } finally { Pop-Location }
} elseif (Test-Path $versionDatei) {
    Write-Host 'Version aus dem Release-Paket.'
} else {
    Write-Host 'Keine Versionsangabe (weder .git noch version.json).'
}

if (-not $OhneModelle) {
    foreach ($name in @('stt', 'tts')) {
        $d = $Dienste | Where-Object { $_.Name -eq $name }
        Schritt "Modelle für $name (einmalig, zusammen etwa 1 GB)"
        Setze-Umgebung $werte $d
        Push-Location $d.Ordner
        try { & (Python-Exe $d) server.py download } finally { Pop-Location }
        if ($LASTEXITCODE -ne 0) { throw "Download der Modelle für $name fehlgeschlagen." }
    }
}

Schritt 'Fertig'
Write-Host "EMILY ist installiert. Starten mit:  windows\EMILY-starten.cmd"
Write-Host "Daten, Modelle und Einstellungen: $Basis"
