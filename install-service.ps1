# Запусти PowerShell от имени администратора.
$ErrorActionPreference = "Stop"
$exe = Join-Path $PSScriptRoot "sensor-service\publish\PCCommandCenter.SensorService.exe"
if (-not (Test-Path $exe)) {
    Write-Host "Сначала запусти build-service.ps1" -ForegroundColor Yellow
    exit 1
}
$service = "PCCommandCenterSensors"
$existing = Get-Service $service -ErrorAction SilentlyContinue
if ($existing) {
    if ($existing.Status -ne "Stopped") { Stop-Service $service -Force }
    sc.exe delete $service | Out-Null
    Start-Sleep -Seconds 2
}
$bin = '"' + $exe + '"'
sc.exe create $service binPath= $bin start= auto DisplayName= "PC Command Center Sensor Service" obj= LocalSystem | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Не удалось создать службу Windows." }
sc.exe description $service "Сбор датчиков CPU, GPU, материнской платы и вентиляторов для PC Command Center." | Out-Null
Start-Service $service
Start-Sleep -Seconds 2
try {
    $health = Invoke-RestMethod "http://127.0.0.1:18085/health" -TimeoutSec 3
    Write-Host "Служба установлена и отвечает: $($health.service)" -ForegroundColor Green
} catch {
    Write-Host "Служба установлена, но API пока не отвечает. Проверь журнал службы и права доступа." -ForegroundColor Yellow
}
