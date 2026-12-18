@echo off
:: MPN System Launcher - MarketPulse Nexus (No Kill Version)
:: Launch Dashboard without disturbing other systems
:: If ports are in use, please change port numbers below
chcp 65001 >nul
setlocal EnableDelayedExpansion
title MPN System Launcher - MarketPulse Nexus (No Kill)
color 0A

:: ============================================================
:: MPN System Launcher v1.1 - No Kill
:: ============================================================

set "VERBOSE_MODE=1"
set "DASHBOARD_HTML=Dashboard.html"
set "LOG_FILE=launch_log_mpn.txt"
:: [v1.2] แยกพอร์ตจาก FX5 System Launcher (9105/9106/9182) เพื่อเปิดพร้อมกันได้
:: FX5 System Launcher = FX5_EA magic 654321 (ports 9105/9106/9182)
:: BlueSigma/MPN        = MPN_EA magic 123456 (ports 9115/9116/9192)
set "HTTP_PORT=9115"
set "WS_PORT_DATA=9116"
set "WS_PORT_CMD=9192"
set "FX5_DASH_CONFIG=MPN_CONFIG.py"
:: vihokai-siri Worker API key (KV namespace API_KEYS)
:: NOT stored in this file anymore - ai_bridge.py loads it from ai.env at import
:: (ai.env is gitignored). To override, put VIHOKAI_API_KEY=sk-thai-xxxx in ai.env

:: (Change ports above to avoid conflicts with other instances)

:: Start logging
echo %DATE% %TIME% - Starting MPN Launcher (No Kill) > "%LOG_FILE%"
cd /d "%~dp0"
echo [INFO] Current folder: %CD% >> "%LOG_FILE%"

:: 1. Auto-detect MPN_EA.py
if exist "MPN_EA.py" goto :found

echo [INFO] MPN_EA.py not found in %CD%. Searching known locations...
set "SEARCH_PATHS=C:\MPN_EN C:\MPN C:\MarketPulseNexus C:\MPN_Bot C:\Users\%USERNAME%\Desktop\MPN D:\MPN"
set "FOUND_DIR="

for %%d in (%SEARCH_PATHS%) do (
    if exist "%%d\MPN_EA.py" (
        set "FOUND_DIR=%%d"
        goto :found_dir
    )
)

echo.
echo [WARNING] Cannot find MPN_EA.py automatically.
choice /c yn /n /m "Search entire C: drive? (y/n): "
if errorlevel 2 goto :manual
if errorlevel 1 goto :search_drive

:search_drive
echo Searching C: drive (may take a while)...
for /f "delims=" %%i in ('dir /s /b "C:\MPN_EA.py" 2^>nul') do (
    set "FOUND_DIR=%%~dpi"
    goto :found_dir
)

:manual
echo.
echo Please enter the folder path containing MPN_EA.py (e.g., C:\MPN_EN):
set /p "USER_DIR="
if exist "%USER_DIR%\MPN_EA.py" (
    set "FOUND_DIR=%USER_DIR%"
    goto :found_dir
) else (
    echo [ERROR] MPN_EA.py not found in "%USER_DIR%"
    pause
    exit /b 1
)

:found_dir
cd /d "!FOUND_DIR!"
echo [OK] Working directory: %CD%
echo %DATE% %TIME% - Working dir: %CD% >> "%LOG_FILE%"

:found
echo.
echo =============================================
echo   MPN System Launcher (No Kill)
echo   MarketPulse Nexus (WeightedStrategy30Candle)
echo   Does NOT kill existing processes
echo =============================================
echo.

:: 2. Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found
    echo %DATE% %TIME% - Python not found >> "%LOG_FILE%"
    pause
    exit /b 1
)
for /f "tokens=2" %%i in ('python --version 2^>^&1') do set PY_VER=%%i
echo [OK] Python %PY_VER% found
echo %DATE% %TIME% - Python %PY_VER% >> "%LOG_FILE%"

:: 3. Upgrade pip
echo.
echo Upgrading pip...
python -m pip install --upgrade pip >nul 2>&1

:: 4. Check required Python packages
echo.
echo Checking required Python packages...
set "PACKAGES=MetaTrader5 pandas numpy scipy matplotlib websockets pykalman statsmodels yfinance"
set "MISSING_PACKAGES=0"

for %%p in (%PACKAGES%) do (
    echo   --- %%p ---
    pip show %%p >nul 2>&1
    if errorlevel 1 (
        echo   Installing %%p ...
        if "%VERBOSE_MODE%"=="1" (pip install --no-cache-dir %%p) else (pip install --no-cache-dir %%p >nul 2>&1)
        if errorlevel 1 (
            echo   [WARNING] Failed %%p
            echo %DATE% %TIME% - Failed %%p >> "%LOG_FILE%"
            set "MISSING_PACKAGES=1"
        ) else (
            echo   [OK] %%p installed
        )
    ) else (
        set "IMPORT_TEST=%%p"
        if "%%p"=="coinmetrics-api-client" set "IMPORT_TEST=coinmetrics.api_client"
        python -c "import !IMPORT_TEST!" >nul 2>&1
        if errorlevel 1 (
            echo   [WARNING] %%p import error - reinstalling
            pip install --force-reinstall --no-cache-dir %%p >nul 2>&1
        ) else (
            echo   [OK] %%p OK
        )
    )
    echo.
)

:: 5. Check Visual C++ Redistributable (optional)
echo Checking Visual C++ Redistributable...
reg query "HKLM\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64" >nul 2>&1
if errorlevel 1 (
    echo [WARNING] VC++ not found - attempting silent install...
    powershell -NoProfile -Command "Invoke-WebRequest -Uri 'https://aka.ms/vs/17/release/vc_redist.x64.exe' -OutFile '$env:TEMP\vc_redist.x64.exe'" >nul 2>&1
    if exist "%TEMP%\vc_redist.x64.exe" (
        start /wait "" "%TEMP%\vc_redist.x64.exe" /install /quiet /norestart
        del "%TEMP%\vc_redist.x64.exe" >nul 2>&1
    )
) else (
    echo [OK] VC++ already installed
)

:: 6. Check critical files
echo.
echo Checking required files...
echo Current directory: %CD%
echo %DATE% %TIME% - Dir: %CD% >> "%LOG_FILE%"

set "MISSING_CRITICAL=0"
set "MISSING_OPTIONAL=0"

:: === CRITICAL FILES ===
if not exist "MPN_EA.py" (echo [ERROR] MPN_EA.py missing & set "MISSING_CRITICAL=1") else (echo [OK] MPN_EA.py)
if not exist "MPN.py" (echo [ERROR] MPN.py missing & set "MISSING_CRITICAL=1") else (echo [OK] MPN.py)
if not exist "MPN_CONFIG.py" (echo [ERROR] MPN_CONFIG.py missing & set "MISSING_CRITICAL=1") else (echo [OK] MPN_CONFIG.py)
if not exist "dashboard_server_v5.py" (echo [ERROR] dashboard_server_v5.py missing & set "MISSING_CRITICAL=1") else (echo [OK] dashboard_server_v5.py)
if not exist "mt5_credentials.py" (echo [ERROR] mt5_credentials.py missing - MT5 login will fail! & set "MISSING_CRITICAL=1") else (echo [OK] mt5_credentials.py)
if not exist "mt5_config.json" (echo [WARNING] mt5_config.json not found - MT5 connection may fail) else (echo [OK] mt5_config.json)

:: === OPTIONAL FILES ===
if not exist "weighted_strategy_30_candle.py" (echo [INFO] weighted_strategy_30_candle.py not found - WeightedStrategy30Candle disabled) else (echo [OK] weighted_strategy_30_candle.py)
if not exist "candlestick_scanner5.py" (echo [INFO] candlestick_scanner5.py not found - advanced candle patterns disabled) else (echo [OK] candlestick_scanner5.py)
if not exist "difgeq_all_indicators.py" (echo [INFO] difgeq_all_indicators.py not found - DE indicators disabled) else (echo [OK] difgeq_all_indicators.py)
if not exist "MT5_Indicators_with_Differential_Equations_Enhancement.py" (echo [INFO] DE enhancement not found - fallback enabled) else (echo [OK] MT5_Indicators_with_Differential_Equations_Enhancement.py)
if not exist "technical_analyzer.py" (echo [INFO] technical_analyzer.py not found - advanced analysis disabled) else (echo [OK] technical_analyzer.py)
if not exist "OnchainMT5Indicators.py" (echo [INFO] OnchainMT5Indicators.py not found - onchain features disabled) else (echo [OK] OnchainMT5Indicators.py)
if not exist "QuantumMT5Indicators.py" (echo [INFO] QuantumMT5Indicators.py not found - quantum features disabled) else (echo [OK] QuantumMT5Indicators.py)

:: Dashboard HTML
set "DASHBOARD_HTML_FOUND="
if exist "%DASHBOARD_HTML%" (set "DASHBOARD_HTML_FOUND=1" & echo [OK] %DASHBOARD_HTML%) else if exist "Dashboard.html" (set "DASHBOARD_HTML=Dashboard.html" & set "DASHBOARD_HTML_FOUND=1" & echo [OK] Dashboard.html) else (echo [WARNING] No dashboard HTML)

if "%MISSING_CRITICAL%"=="1" (
    echo.
    echo =============================================
    echo   MISSING CRITICAL FILES - ABORT
    echo =============================================
    echo Please ensure all critical files are in: %CD%
    pause
    exit /b 1
)

:: 7. Pre-flight MT5 check - fail fast instead of launching a dead stack
echo.
echo =============================================
echo   Pre-flight: MT5 connection check
echo =============================================
python mt5_credentials.py
if errorlevel 1 (
    echo.
    echo =============================================
    echo   MT5 CONNECTION FAILED - ABORT
    echo =============================================
    echo The MT5 terminal/account problem is shown above.
    echo Fix it, then run this launcher again.
    echo Common cause: demo account expired - open a new one in MT5.
    pause
    exit /b 1
)
echo [OK] MT5 connected.

:: 8. (Skip killing existing processes - do not disturb other systems)
echo.
echo [INFO] Skipping kill of existing processes to avoid disturbing other systems.
echo [INFO] Local install ports (do NOT conflict with Docker MPN stack 9005/9006/8782):
echo        HTTP=%HTTP_PORT%, WS_DATA=%WS_PORT_DATA%, WS_CMD=%WS_PORT_CMD%
echo.

:: 8b. Launch services
echo.
echo Starting Dashboard WebSocket Server (ports %WS_PORT_DATA%/%WS_PORT_CMD%)...
:: ส่งพอร์ต + config source ให้ dashboard_server อ่าน MPN_CONFIG (magic 123456)
set "MPN_WS_DATA_PORT=%WS_PORT_DATA%"
set "MPN_WS_CMD_PORT=%WS_PORT_CMD%"
start "MPN Dashboard Server" cmd /k python -u dashboard_server_v5.py
timeout /t 3 >nul

echo Starting MPN EA (MarketPulse Nexus Trading Engine)...
start "MPN EA - MarketPulse Nexus" cmd /k python MPN_EA.py
timeout /t 2 >nul

echo Starting HTTP Server...
start "MPN HTTP Server" cmd /k python -m http.server %HTTP_PORT%
timeout /t 1 >nul

:: 9b. Health check - verify the services are REALLY listening
echo.
echo Waiting 15s for services to come up...
timeout /t 15 >nul

set "HC_FAIL=0"
powershell -NoProfile -Command "$bad=@(); foreach($p in 9115,9116,9192){ $c=New-Object System.Net.Sockets.TcpClient; try{ $c.Connect('127.0.0.1',$p); if($c.Connected){ Write-Host ('  [OK]   port ' + $p) } else { $bad += $p } }catch{ $bad += $p } finally{ $c.Close() } }; if($bad.Count -gt 0){ Write-Host ('  [FAIL] not listening: ' + ($bad -join ', ')); exit 1 } else { exit 0 }"

if errorlevel 1 set "HC_FAIL=1"

:: 10. Auto open browser only when the dashboard is actually listening
if "%HC_FAIL%"=="0" if defined DASHBOARD_HTML_FOUND start "" "http://localhost:%HTTP_PORT%/%DASHBOARD_HTML%"

:: 11. Summary
echo.
if "%HC_FAIL%"=="0" (
    echo =============================================
    echo   ALL SYSTEMS RUNNING - MarketPulse Nexus
    echo =============================================
) else (
    echo =============================================
    echo   PARTIAL START - SOME SERVICES ARE DOWN
    echo =============================================
    echo   Check the black command windows for the real error.
    echo   Ports 9115/9116/9192 must all be listening.
    echo   If they are busy, close the old instance first.
)
echo.
echo   - EA Name      : MPN_EA.py (MarketPulse Nexus)
echo   - Config       : MPN_CONFIG.py
echo   - Strategy     : WeightedStrategy30Candle + Candle Confirmation
if defined DASHBOARD_HTML_FOUND (
    echo   - Dashboard   : http://localhost:%HTTP_PORT%/%DASHBOARD_HTML%
) else (
    echo   - Dashboard   : Not available
)
echo   - Data WS     : ws://localhost:%WS_PORT_DATA%
echo   - Command WS  : ws://localhost:%WS_PORT_CMD%
echo   - Magic Number: Check MPN_CONFIG.py
echo.
echo   Log: %LOG_FILE%
echo   Close each command window to stop the system
echo   If ports conflict, change ports and run again
echo =============================================
pause