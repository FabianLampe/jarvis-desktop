# J.A.R.V.I.S. unter Windows einrichten - aufgerufen von setup_windows.bat
# Python 3.11, .venv + Pakete, eigene Einstellungen, Ollama, Modelle (fragt vor Installationen/Downloads).
# Nur ASCII in dieser Datei: Windows PowerShell 5.1 liest UTF-8 ohne BOM als ANSI.
$ErrorActionPreference = "Continue"   # Fehler externer Programme werden ueber $LASTEXITCODE geprueft
Set-Location (Split-Path -Parent $PSScriptRoot)

function Ask($question) {
    $a = Read-Host "$question [j/N]"
    return $a -match '^(j|ja|y|yes)$'
}

function Refresh-Path {
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" +
                [Environment]::GetEnvironmentVariable("Path", "User")
}

function Has-Winget { return [bool](Get-Command winget -ErrorAction SilentlyContinue) }

function Ollama-Up {
    try { Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 2 -ErrorAction Stop | Out-Null; return $true }
    catch { return $false }
}

function Find-Python311 {
    # Liefert den vollstaendigen Pfad zu python.exe (3.11) oder $null
    if (Get-Command py -ErrorAction SilentlyContinue) {
        try {
            $exe = (& py -3.11 -c "import sys; print(sys.executable)" 2>$null | Select-Object -First 1)
            if ($LASTEXITCODE -eq 0 -and $exe -and (Test-Path $exe)) { return [string]$exe }
        } catch { }
    }
    $candidate = Join-Path $env:LOCALAPPDATA "Programs\Python\Python311\python.exe"
    if (Test-Path $candidate) { return [string]$candidate }
    return $null
}

Write-Host "== 1/5 Python 3.11"
$python = Find-Python311
if (-not $python) {
    if ((Has-Winget) -and (Ask "Python 3.11 fehlt. Mit winget installieren?")) {
        winget install -e --id Python.Python.3.11 --scope user --accept-package-agreements --accept-source-agreements
        Refresh-Path
        $python = Find-Python311
    }
    if (-not $python) {
        Write-Host "Python 3.11 noetig: https://www.python.org/downloads/windows/ (Haken bei 'py launcher'), dann erneut starten."
        exit 1
    }
}
Write-Host "Python: $python"

Write-Host "== 2/5 Programmumgebung (.venv, nur in diesem Ordner)"
$venvPy = ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPy)) {
    & $python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "venv konnte nicht angelegt werden" }
}
& $venvPy -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "pip konnte nicht aktualisiert werden" }
& $venvPy -m pip install -r requirements.txt -r requirements-voice.txt
if ($LASTEXITCODE -ne 0) { throw "Paketinstallation fehlgeschlagen (Ausgabe oben)" }

Write-Host "== 3/5 Eigene Einstellungen"
if (-not (Test-Path ".env")) {
    Set-Content -Path ".env" -Value "# Zugangsdaten fuer Integrationen (nie einchecken) - siehe README" -Encoding UTF8
}
if (-not (Test-Path "config.local.yaml")) {
    Copy-Item "config.local.example.yaml" "config.local.yaml"
    Write-Host "config.local.yaml angelegt (eigene Einstellungen dieses Geraets)."
}

Write-Host "== 4/5 Ollama und Sprachmodelle"
$ollamaExe = Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"
if (-not (Ollama-Up)) {
    if (-not (Get-Command ollama -ErrorAction SilentlyContinue) -and -not (Test-Path $ollamaExe)) {
        if ((Has-Winget) -and (Ask "Ollama (lokale Sprachmodelle) fehlt. Mit winget installieren?")) {
            winget install -e --id Ollama.Ollama --accept-package-agreements --accept-source-agreements
            Refresh-Path
        } else {
            Write-Host "Bitte Ollama von https://ollama.com/download installieren und starten."
            Start-Process "https://ollama.com/download"
            Read-Host "Danach Enter druecken"
        }
    }
    $appExe = Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama app.exe"
    if (-not (Ollama-Up) -and (Test-Path $appExe)) { Start-Process $appExe }
    for ($i = 0; $i -lt 20 -and -not (Ollama-Up); $i++) { Start-Sleep -Seconds 1 }
    if (-not (Ollama-Up)) {
        $cmd = if (Get-Command ollama -ErrorAction SilentlyContinue) { "ollama" } elseif (Test-Path $ollamaExe) { $ollamaExe } else { $null }
        if ($cmd) { Start-Process $cmd -ArgumentList "serve" -WindowStyle Hidden }
        for ($i = 0; $i -lt 15 -and -not (Ollama-Up); $i++) { Start-Sleep -Seconds 1 }
    }
}
if (Ollama-Up) {
    Write-Host "Ollama laeuft."
    & $venvPy -m jarvis_core.setup_models
} else {
    Write-Host "Ollama antwortet nicht - Ollama starten und setup_windows.bat erneut ausfuehren."
}
if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    Write-Host "Hinweis: Fuer die Browser-Steuerung Node.js installieren (winget install OpenJS.NodeJS.LTS)."
}

Write-Host "== Standort fuer das Wetter"
& $venvPy -m jarvis_core.location --setup

Write-Host "== 5/5 Pruefung"
& $venvPy -m jarvis_core.doctor
Write-Host ""
Write-Host "Start: start_jarvis.bat (Sprache zusaetzlich: start_daemon.bat)"
