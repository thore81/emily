# Shared settings for EMILY on Windows without Docker (dot-sourced by the other scripts).
# Same architecture as docker-compose.yml: three processes (app, stt, tts) that talk over HTTP,
# each with its own virtual environment built from the same requirements files as the images.
# Windows PowerShell 5.1 compatible (no ?? or ?. operators).

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'  # Invoke-WebRequest is very slow with the progress bar

$Projekt = Split-Path -Parent $PSScriptRoot
# Everything that changes at runtime lives outside the program folder, so a new version can be
# unpacked or pulled without touching data, models or settings.
$Basis = if ($env:EMILY_WIN_DIR) { $env:EMILY_WIN_DIR } else { Join-Path $env:LOCALAPPDATA 'EMILY' }
$Daten = Join-Path $Basis 'daten'          # like the Docker volume "data"
$Modelle = Join-Path $Basis 'modelle'      # like the Docker volume "models"
$Logs = Join-Path $Basis 'logs'
$EnvDatei = Join-Path $Basis '.env'        # same format as .env in the project folder (.env.example)
$ProzessDatei = Join-Path $Basis 'prozesse.json'

$Dienste = @(
    @{ Name = 'tts'; Ordner = Join-Path $Projekt 'tts'; Venv = Join-Path $Basis 'venv-tts' },
    @{ Name = 'stt'; Ordner = Join-Path $Projekt 'stt'; Venv = Join-Path $Basis 'venv-stt' },
    @{ Name = 'app'; Ordner = Join-Path $Projekt 'app'; Venv = Join-Path $Basis 'venv-app' }
)

function Lies-Einstellungen {
    # KEY=VALUE lines of the .env file; defaults for everything the Windows start needs.
    $werte = @{
        APP_BIND = '127.0.0.1'; APP_PORT = '8080'; STT_PORT = '8091'; TTS_PORT = '8092'
        STT_MODEL = 'small'; STT_MODELS = 'base,small'; STT_THREADS = '4'
    }
    if (Test-Path $EnvDatei) {
        foreach ($zeile in Get-Content -Path $EnvDatei -Encoding UTF8) {
            $z = $zeile.Trim()
            if ($z -eq '' -or $z.StartsWith('#') -or -not $z.Contains('=')) { continue }
            $i = $z.IndexOf('=')
            $werte[$z.Substring(0, $i).Trim()] = $z.Substring($i + 1).Trim()
        }
    }
    return $werte
}

function Python-Exe($dienst) {
    return Join-Path $dienst.Venv 'Scripts\python.exe'
}

function Setze-Umgebung($werte, $dienst) {
    # Environment for one service, like the "environment:" blocks in docker-compose.yml.
    # Like docker-compose.yml: only the app gets the whole .env (API key); stt and tts get their own settings.
    foreach ($k in $werte.Keys) {
        if ($dienst.Name -eq 'app' -or $k -like 'STT_*' -or $k -like 'TTS_*') {
            Set-Item -Path "Env:$k" -Value $werte[$k]
        } else {
            Remove-Item -Path "Env:$k" -ErrorAction SilentlyContinue
        }
    }
    $env:PYTHONUTF8 = '1'
    $env:PYTHONUNBUFFERED = '1'
    $env:HF_HUB_DISABLE_TELEMETRY = '1'
    $env:TZ = 'Europe/Berlin'
    $env:STT_MODEL_DIR = Join-Path $Modelle 'whisper'
    $env:TTS_VOICE_DIR = Join-Path $Modelle 'piper'
    if ($dienst.Name -eq 'app') {
        $env:EMILY_DATA_DIR = $Daten
        $env:EMILY_STT_URL = "http://127.0.0.1:$($werte['STT_PORT'])"
        $env:EMILY_TTS_URL = "http://127.0.0.1:$($werte['TTS_PORT'])"
    }
}

function Dienst-Port($werte, $name) {
    switch ($name) {
        'app' { return $werte['APP_PORT'] }
        'stt' { return $werte['STT_PORT'] }
        'tts' { return $werte['TTS_PORT'] }
    }
}

function Dienst-Url($werte, $name) {
    $port = Dienst-Port $werte $name
    if ($name -eq 'app') { return "http://127.0.0.1:$port/emily/healthz" }
    return "http://127.0.0.1:$port/healthz"
}
