# installa_attivita.ps1 - fa partire TG Thot 24 da solo ogni ora al minuto :30.
# Se il PC era spento o in sospensione, il giro perso parte appena il PC torna disponibile.
#
# Uso, in PowerShell nella cartella tg-thot:
#   powershell -ExecutionPolicy Bypass -File .\installa_attivita.ps1
#   powershell -ExecutionPolicy Bypass -File .\installa_attivita.ps1 -AvviaOra
#   powershell -ExecutionPolicy Bypass -File .\installa_attivita.ps1 -Rimuovi
param([switch]$Rimuovi, [switch]$AvviaOra)

$ErrorActionPreference = "Stop"
$cartella = Split-Path -Parent $MyInvocation.MyCommand.Path
$nome = "TG Thot 24"
$bat = Join-Path $cartella "avvia.bat"

if ($Rimuovi) {
    try {
        Unregister-ScheduledTask -TaskName $nome -Confirm:$false -ErrorAction Stop
        Write-Host "Attivita' rimossa."
    } catch {
        & schtasks /Delete /TN $nome /F
    }
    exit 0
}

if (-not (Test-Path $bat)) {
    Write-Host "File avvia.bat non trovato in $cartella"
    exit 1
}

# Python
$haPython = Get-Command python -ErrorAction SilentlyContinue
$haPy = Get-Command py -ErrorAction SilentlyContinue
if (-not $haPython -and -not $haPy) {
    Write-Host "Python non trovato. Installa Python 3 da python.org (spunta 'Add to PATH')."
    exit 1
}

# Librerie
Write-Host "Installazione librerie..."
$req = Join-Path $cartella "requirements.txt"
if ($haPython) { & python -m pip install -r $req --quiet } else { & py -3 -m pip install -r $req --quiet }
if ($LASTEXITCODE -ne 0) {
    Write-Host "Installazione librerie non riuscita. Prova: python -m pip install -r requirements.txt"
    exit 1
}

# Controllo segreti
$manca = @()
if (-not (Test-Path (Join-Path $cartella "client_secret.json"))) { $manca += "client_secret.json (file di Google Cloud)" }
if (-not (Test-Path (Join-Path $cartella "token.json"))) { $manca += "token.json (consenso YouTube gia' dato)" }
$haAzure = $env:AZURE_SPEECH_KEY -or (Test-Path (Join-Path $cartella "azure_speech_config.json"))
if (-not $haAzure) { $manca += "azure_speech_config.json con la chiave Azure, oppure variabile AZURE_SPEECH_KEY" }
$haGemini = $env:GEMINI_API_KEY -or (Test-Path (Join-Path $cartella "gemini_api_key.txt"))
if (-not $haGemini) { $manca += "gemini_api_key.txt con la chiave Google AI Studio (Gemini)" }
if ($manca.Count -gt 0) {
    Write-Host ""
    Write-Host "Mancano questi segreti nella cartella $cartella :"
    foreach ($m in $manca) { Write-Host "  - $m" }
    Write-Host ""
    Write-Host "Copiali nella cartella e rilancia questo script."
    exit 1
}

# Prossimo minuto :30
$adesso = Get-Date
$prossimo = $adesso.Date.AddHours($adesso.Hour).AddMinutes(30)
if ($prossimo -le $adesso) { $prossimo = $prossimo.AddHours(1) }
$ora = $prossimo.ToString("HH:mm")

# Registra l'attivita': prima con i comandi di PowerShell (recupera i giri persi),
# se non disponibili usa schtasks.
$registrata = $false
try {
    $azione = New-ScheduledTaskAction -Execute $bat -WorkingDirectory $cartella
    $trigger = New-ScheduledTaskTrigger -Once -At $prossimo -RepetitionInterval (New-TimeSpan -Hours 1)
    $impostazioni = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 1)
    Register-ScheduledTask -TaskName $nome -Action $azione -Trigger $trigger -Settings $impostazioni -Description "TG Thot 24: ciclo orario al minuto :30" -Force | Out-Null
    $registrata = $true
} catch {
    Write-Host "Registrazione con PowerShell non riuscita, provo con schtasks..."
}
if (-not $registrata) {
    & schtasks /Create /TN $nome /SC HOURLY /ST $ora /TR "`"$bat`"" /F
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Registrazione non riuscita. Prova ad aprire PowerShell come amministratore."
        exit 1
    }
}

Write-Host ""
Write-Host "Attivita' registrata: TG Thot 24 parte ogni ora al minuto :30, la prima volta alle $ora."
Write-Host "Se il PC era spento o in sospensione, il giro perso parte appena il PC torna disponibile."
Write-Host "Il ciclo pubblica solo se sono passate almeno 2,5 ore dall'ultimo video e non e' notte."
Write-Host "Il PC deve essere acceso e l'utente deve aver fatto l'accesso a Windows."
Write-Host "Registro: $(Join-Path $cartella 'log.txt')"
Write-Host "Per togliere l'attivita': .\installa_attivita.ps1 -Rimuovi"

if ($AvviaOra) {
    Write-Host ""
    Write-Host "Avvio subito un giro..."
    try { Start-ScheduledTask -TaskName $nome } catch { & schtasks /Run /TN $nome }
}
