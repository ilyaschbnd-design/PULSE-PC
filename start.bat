@echo off
chcp 65001 >nul
title PC Command Center 4.0
cd /d "%~dp0"
echo ==========================================
echo       PC COMMAND CENTER 4.0
echo ==========================================
echo.
python --version >nul 2>&1
if errorlevel 1 (
  echo Python не найден. Установи Python 3.10 или новее.
  pause
  exit /b 1
)
echo Проверка зависимостей...
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo Не удалось установить зависимости Python.
  pause
  exit /b 1
)
echo.
powershell -NoProfile -Command "try { Invoke-RestMethod http://127.0.0.1:18085/health -TimeoutSec 2 | Out-Null; Write-Host 'Фоновая служба датчиков: ONLINE' -ForegroundColor Green } catch { Write-Host 'Фоновая служба датчиков не найдена. Установи её через build-service.ps1 и install-service.ps1.' -ForegroundColor Yellow }"
echo.
python app.py
pause
