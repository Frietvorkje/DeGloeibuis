@echo off
rem ------------------------------------------------------------------
rem  Bouwt Etherpiraat.exe in de map "program".
rem  Dubbelklik dit bestand; daarna staat de radio in program\Etherpiraat.exe
rem ------------------------------------------------------------------
setlocal
cd /d "%~dp0"

set "APP=Etherpiraat"
set "OUT=program"
set "WORK=%OUT%\build"

echo [1/3] Benodigde pakketten installeren...
python -m pip install --quiet --upgrade pyinstaller -r requirements.txt || goto :error

echo [2/3] %APP%.exe bouwen (dit duurt even)...
if not exist "%WORK%" mkdir "%WORK%"
python -c "from engine.artwork import write_icon_ico; write_icon_ico(r'%WORK%\%APP%.ico')" || goto :error
python -m PyInstaller --noconfirm --clean --log-level WARN ^
    --onefile --windowed --name "%APP%" --icon "%CD%\%WORK%\%APP%.ico" ^
    --distpath "%OUT%" --workpath "%WORK%" --specpath "%WORK%" ^
    etherpiraat.py || goto :error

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
echo Let op: VLC moet op de computer geinstalleerd zijn voor het geluid.
echo.
pause
exit /b 0

:error
echo.
echo Bouwen mislukt, kijk hierboven voor de foutmelding.
pause
exit /b 1
