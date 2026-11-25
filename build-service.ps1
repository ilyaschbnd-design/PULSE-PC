$ErrorActionPreference = "Stop"
$project = Join-Path $PSScriptRoot "sensor-service\PCCommandCenter.SensorService.csproj"
$publish = Join-Path $PSScriptRoot "sensor-service\publish"
if (-not (Get-Command dotnet -ErrorAction SilentlyContinue)) {
    Write-Host ".NET 8 SDK не найден. Установи .NET 8 SDK с https://dotnet.microsoft.com/download/dotnet/8.0" -ForegroundColor Yellow
    exit 1
}
dotnet publish $project -c Release -r win-x64 --self-contained true -o $publish -p:PublishSingleFile=true -p:IncludeNativeLibrariesForSelfExtract=true
if ($LASTEXITCODE -ne 0) { throw "Сборка службы завершилась с ошибкой." }
Write-Host "Готово: $publish" -ForegroundColor Green
