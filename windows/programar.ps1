# Crea la tarea "Radar banca" en Windows: cada día revisa si hay un mes nuevo y, si lo hay, lo sube a GitHub.
# Uso, desde la carpeta del proyecto:  powershell -ExecutionPolicy Bypass -File windows\programar.ps1
# Para quitarla:                       Unregister-ScheduledTask -TaskName "Radar banca"
$ErrorActionPreference = "Stop"
$raiz = Split-Path $PSScriptRoot -Parent
$python = Join-Path $raiz ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    python -m venv (Join-Path $raiz ".venv")
    if ($LASTEXITCODE) { throw "No se pudo crear el entorno de Python." }
}
& $python -m pip install --quiet -r (Join-Path $raiz "requirements.txt")
if ($LASTEXITCODE) { throw "No se pudieron instalar las librerias." }

$orden = "/d /c `"set PYTHONUTF8=1&& `"$python`" -m radar.actualizar > actualizar.log 2>&1`""
$accion = New-ScheduledTaskAction -Execute "cmd.exe" -Argument $orden -WorkingDirectory $raiz
$hora = New-ScheduledTaskTrigger -Daily -At "12:30"
# Si la computadora estaba apagada a esa hora, corre cuando se enciende. Sin permisos de administrador.
$ajustes = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 1)
Register-ScheduledTask -TaskName "Radar banca" -Action $accion -Trigger $hora -Settings $ajustes -Force | Out-Null
Write-Output "Lista. El resultado de cada revision queda en actualizar.log"
