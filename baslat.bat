@echo off
chcp 65001 >nul
title Web SQL Asistan Paneli
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo Python bulunamadi. Lutfen https://www.python.org adresinden Python kurun.
    pause
    exit /b 1
)

python -c "import flask" >nul 2>nul
if errorlevel 1 (
    echo Gerekli paketler kuruluyor, lutfen bekleyin...
    python -m pip install -r requirements.txt
)

echo.
echo Panel baslatiliyor: http://127.0.0.1:5000
echo Kapatmak icin bu pencereyi kapatin.
echo.
start "" cmd /c "timeout /t 2 >nul & start http://127.0.0.1:5000"
python app.py
pause
