# Запусти PowerShell от имени администратора.
$service = "PCCommandCenterSensors"
$s = Get-Service $service -ErrorAction SilentlyContinue
if ($s) {
    if ($s.Status -ne "Stopped") { Stop-Service $service -Force }
    sc.exe delete $service
    Write-Host "Служба датчиков удалена. Остальные файлы проекта не затронуты." -ForegroundColor Green
} else {
    Write-Host "Служба не установлена."
}
