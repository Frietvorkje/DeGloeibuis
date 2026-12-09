@echo off
rem ------------------------------------------------------------------
rem  Bouwt DeGloeibuis.exe in de map "program".
rem  Dubbelklik dit bestand; daarna staat de radio in program\DeGloeibuis.exe
rem ------------------------------------------------------------------
setlocal
cd /d "%~dp0"

set "APP=DeGloeibuis"
set "OUT=program"
set "WORK=%OUT%\build"
rem Een .venv naast dit bestand heeft voorrang op de Python van het systeem.
set "PYTHON=python"
if exist "%~dp0.venv\Scripts\python.exe" set "PYTHON=%~dp0.venv\Scripts\python.exe"

echo [1/3] Benodigde pakketten installeren...
"%PYTHON%" -m pip --version >nul 2>nul
if errorlevel 1 (
    "%PYTHON%" -m ensurepip --upgrade || goto :error
)
"%PYTHON%" -m pip install --quiet --upgrade pyinstaller -r requirements.txt || goto :error

echo [2/3] %APP%.exe bouwen (dit duurt even)...
if not exist "%WORK%" mkdir "%WORK%"
"%PYTHON%" -c "from engine.artwork import write_icon_ico; write_icon_ico(r'%WORK%\%APP%.ico')" || goto :error
"%PYTHON%" -m PyInstaller --noconfirm --clean --log-level WARN ^
    --onefile --windowed --name "%APP%" --icon "%CD%\%WORK%\%APP%.ico" ^
    --distpath "%OUT%" --workpath "%WORK%" --specpath "%WORK%" ^
    gloeibuis.py || goto :error

echo [3/3] Opruimen...
rem Virusscanners houden de bouwbestanden soms nog even vast: een paar keer proberen.
for /l %%i in (1,1,5) do (
    if exist "%WORK%" (
        rmdir /s /q "%WORK%" 2>nul
        if exist "%WORK%" timeout /t 1 /nobreak >nul
    )
)

echo.
echo Klaar! Je radio staat in: %~dp0%OUT%\%APP%.exe
echo.
pause
exit /b 0

:error
echo.
echo Bouwen mislukt, kijk hierboven voor de foutmelding.
pause
exit /b 1
