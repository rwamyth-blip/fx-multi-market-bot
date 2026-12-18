@echo off
:: FX5 System Launcher - CYP4 Style v3.6 (robust startup + health check + Docker-safe ports)
chcp 65001 >nul
setlocal EnableDelayedExpansion
title FX5 System Launcher - Auto-Detect & Auto-Fix
color 0A
:: รันจากโฟลเดอร์ของไฟล์ .bat เสมอ (กันปัญหา double-click แล้ว cwd เป็น System32)
cd /d "%~dp0"

:: ============================================================
:: FX5 System Launcher v3.6 - ใช้โครงสร้างแบบ CYP4
:: Auto-detect working directory + Auto-fix + ติดตั้งแพ็กเกจเพิ่ม
:: [v3.5] เพิ่ม health check หลังเริ่มระบบ, log file อยู่ในโฟลเดอร์สคริปต์,
::        ตัวเลือก SKIP_PIP_INSTALL / KILL_PORT_PROCESSES, ตรวจ YfinanceImport.py
::        และเริ่ม dashboard_server_v5.py แบบ python -u (log ไม่ค้าง buffer)
:: [v3.6] ย้ายพอร์ตเป็น HTTP 9105 / WS 9106 / CMD 9182 กันชน Docker
::        (minio 9000-9001, mpn-dashboard 9005-9006 + 8782)
:: [v3.2] เปิด FX5_EA.PY - Trading Engine + AI bridge และ
::        AI_EA.py - AI Hub สรุประบบ + ให้คะแนน FX5 ทุก symbol
::        แทน FX5.py เดิม (FX5.py ยังถูกใช้เป็น library ของ EA)
:: [v3.2] แก้ bug: เดิมเช็ค diagnostic_fx5.py ซึ่งไม่มีจริงในโฟลเดอร์
::        (มีแต่ diagnostic_v5.py) ทำให้หน้าต่าง Diagnostic ไม่เคยเปิด
:: [v3.2] โหมดทดสอบหา BUG: ตัวแปร SKIP_STARTUP_SLTP / RUN_SCANNER_TEST /
::        RUN_LOCAL_AI ด้านล่าง - ปรับ 0/1 ได้ตามต้องการ
:: ============================================================

set "VERBOSE_MODE=1"
set "DASHBOARD_HTML=Dashboard.html"
set "LOG_FILE=%~dp0launch_log_fx5.txt"
:: ---- [v3.6] เลี่ยงพอร์ตที่ Docker ในเครื่องใช้อยู่ ----
:: vihokai-security-minio = 9000-9001, mpn-dashboard = 9005-9006 + 8782
:: เลือก 9105/9106/9182 (Dashboard.html รองรับ local install ชุดนี้อยู่แล้ว)
set "HTTP_PORT=9105"
set "WS_PORT_DATA=9106"
set "WS_PORT_CMD=9182"
set "CONTROL_PORT=9010"

:: ---- [v3.5] ตัวเลือกเพิ่มเติม ----
:: SKIP_PIP_INSTALL=1 = ข้าม pip upgrade + ตรวจ/ติดตั้งแพ็กเกจ (เปิดระบบเร็วขึ้น)
set "SKIP_PIP_INSTALL=0"
:: KILL_PORT_PROCESSES=1 = ปิดโปรเซสที่ยึดพอร์ตของ FX5 ก่อนเริ่มใหม่ (0 = ปิดเฉพาะตามชื่อหน้าต่าง)
set "KILL_PORT_PROCESSES=1"
:: จำนวนวินาทีที่รอตรวจว่า Dashboard/HTTP/Control server ฟังพอร์ตจริงหลังเริ่ม
set "HEALTH_WAIT_SECONDS=15"

:: ---- [v3.3] vihokai-siri Worker API key (KV API_KEYS) — แก้ "AI call failed: HTTP 401" ----
:: ai_bridge.py อ่านจาก env VIHOKAI_API_KEY (key เดียวกับ test_ai_ea.ps1 / BlueSigma Installation.bat)
:: ถ้ามีการ set key จากสภาพแวดล้อมอยู่แล้ว จะไม่ทับค่าที่ตั้งไว้
if not defined VIHOKAI_API_KEY echo [WARN] VIHOKAI_API_KEY is not set - AI bridge will be disabled

:: ---- [v3.2] ไฟล์หลักที่จะเปิด ----
set "EA_FILE=FX5_EA.PY"
set "AI_HUB=analyze\AI_EA.py"
:: อาร์กิวเมนต์ของ AI Hub: --fx5 = ให้คะแนนทุก symbol, --fx5-limit = จำกัดจำนวน
set "AI_HUB_ARGS=--mode local --fx5 --fx5-limit 25 --fx5-top 10"

:: ---- [v3.2] โหมดทดสอบหา BUG - 1 = เปิด / 0 = ปิด ----
:: SKIP_STARTUP_SLTP=1 ข้ามลูปแก้ SL/TP ออเดอร์เก่าตอน EA สตาร์ต
::   - ทดสอบหา BUG / ทดสอบ AI pipeline → ใช้ 1 (เร็วมาก)
::   - เดินเทรดจริงเต็มรูปแบบ → เปลี่ยนเป็น 0
set "SKIP_STARTUP_SLTP=1"
:: เปิดหน้าต่าง self-test ของ most_active_scanner.py - Realtime Most Active VALUE+VOLUME
set "RUN_SCANNER_TEST=0"
:: เปิด local AI server port 8080 เสริม ไว้เทส ai_bridge แบบ local
set "RUN_LOCAL_AI=0"

:: บังคับ UTF-8 ทุกหน้าต่าง Python - ภาษาไทย/อีโมจิใน log ไม่เพี้ยน
set "PYTHONIOENCODING=utf-8"
set "PYTHONUTF8=1"
set "PYTHONUNBUFFERED=1"

:: Start logging (LOG_FILE อยู่ในโฟลเดอร์เดียวกับ launcher แล้ว เพราะ cd ด้านบน)
echo %DATE% %TIME% - Starting FX5 Launcher (CYP4-style) > "%LOG_FILE%"
echo [INFO] Trying current folder: %CD% >> "%LOG_FILE%"

:: 1. Auto-detect FX5.py
if exist "FX5.py" goto :found

echo [INFO] FX5.py not found in %CD%. Searching known locations...
set "SEARCH_PATHS=C:\FX5 C:\ForexBot C:\MT5_Bots C:\Users\%USERNAME%\Desktop\FX5 D:\FX5"
set "FOUND_DIR="

for %%d in (%SEARCH_PATHS%) do (
    if exist "%%d\FX5.py" (
        set "FOUND_DIR=%%d"
        goto :found_dir
    )
)

:: Ask to search entire C: drive
echo.
echo [WARNING] ไม่พบ FX5.py อัตโนมัติ
choice /c yn /n /m "ค้นหาทั้งไดรฟ์ C: ไหม? (y/n): "
if errorlevel 2 goto :manual
if errorlevel 1 goto :search_drive

:search_drive
echo Searching C: drive (อาจใช้เวลา)...
for /f "delims=" %%i in ('dir /s /b "C:\FX5.py" 2^>nul') do (
    set "FOUND_DIR=%%~dpi"
    goto :found_dir
)

:manual
echo.
echo กรุณาใส่ path โฟลเดอร์ที่มี FX5.py (เช่น C:\FX5):
set /p "USER_DIR="
if exist "%USER_DIR%\FX5.py" (
    set "FOUND_DIR=%USER_DIR%"
    goto :found_dir
) else (
    echo [ERROR] ไม่พบ FX5.py ใน "%USER_DIR%"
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
echo   FX5 System Launcher - Full Suite v3.6 - CYP4
echo   FX5_EA + AI_EA AI Hub + Dashboard + Diagnostic
echo =============================================
echo.

:: 2. Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] ไม่พบ Python
    echo %DATE% %TIME% - Python not found >> "%LOG_FILE%"
    pause
    exit /b 1
)
for /f "tokens=2" %%i in ('python --version 2^>^&1') do set PY_VER=%%i
echo [OK] Python %PY_VER% found
echo %DATE% %TIME% - Python %PY_VER% >> "%LOG_FILE%"

:: 3. Upgrade pip
if "%SKIP_PIP_INSTALL%"=="1" (
    echo [INFO] SKIP_PIP_INSTALL=1 - ข้าม pip upgrade และการตรวจ/ติดตั้งแพ็กเกจ
    echo %DATE% %TIME% - SKIP_PIP_INSTALL=1 >> "%LOG_FILE%"
    goto :after_pip
)
echo.
echo Upgrading pip...
python -m pip install --upgrade pip >nul 2>&1

:: 4. Check packages with import test (เพิ่มแพ็กเกจที่จำเป็น)
echo.
echo Checking required Python packages...
set "PACKAGES=MetaTrader5 pandas numpy scipy matplotlib mplfinance websockets pykalman statsmodels coinmetrics-api-client ccxt yfinance"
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

:after_pip

:: 5. Check VC++
echo Checking Visual C++ Redistributable...
reg query "HKLM\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64" >nul 2>&1
if errorlevel 1 (
    echo [WARNING] VC++ not found - installing...
    powershell -NoProfile -Command "Invoke-WebRequest -Uri 'https://aka.ms/vs/17/release/vc_redist.x64.exe' -OutFile '$env:TEMP\vc_redist.x64.exe'" >nul 2>&1
    if exist "%TEMP%\vc_redist.x64.exe" (
        start /wait "" "%TEMP%\vc_redist.x64.exe" /install /quiet /norestart
        del "%TEMP%\vc_redist.x64.exe" >nul 2>&1
    )
) else (
    echo [OK] VC++ already installed
)

:: 6. Check files (critical + plugins)
echo.
echo Checking required files...
echo Current directory: %CD%
echo %DATE% %TIME% - Dir: %CD% >> "%LOG_FILE%"

set "MISSING_CRITICAL=0"

if not exist "FX5.py" (echo [ERROR] FX5.py missing - EA ต้องใช้เป็น library & set "MISSING_CRITICAL=1") else (echo [OK] FX5.py = library ของ EA)
if not exist "%EA_FILE%" (echo [ERROR] %EA_FILE% missing & set "MISSING_CRITICAL=1") else (echo [OK] %EA_FILE% = Trading Engine + AI bridge)
if exist "%AI_HUB%" (echo [OK] %AI_HUB% = AI Hub) else (echo [WARNING] %AI_HUB% missing - ข้ามหน้าต่าง AI Hub)
if exist "most_active_scanner.py" (echo [OK] most_active_scanner.py = Realtime Most Active scanner) else (echo [INFO] most_active_scanner.py ไม่มี - ข้าม scanner test)
if not exist "dashboard_server_v5.py" (echo [ERROR] dashboard_server_v5.py missing & set "MISSING_CRITICAL=1") else (echo [OK] dashboard_server_v5.py)

:: mt5_credentials
if not exist "mt5_credentials.py" (
    echo [WARNING] mt5_credentials.py missing - MT5 login may fail!
    echo %DATE% %TIME% - mt5_credentials.py missing >> "%LOG_FILE%"
) else (
    echo [OK] mt5_credentials.py
)

:: Plugins
set "MISSING_PLUGINS=0"
if not exist "FXCON5.py" (echo [WARNING] FXCON5.py missing & set "MISSING_PLUGINS=1") else (echo [OK] FXCON5.py)
if exist "YfinanceImport.py" (echo [OK] YfinanceImport.py = stock watchlists TH/US) else (echo [WARNING] YfinanceImport.py missing - FXCON5 จะใช้ watchlist เฉพาะในไฟล์)
if exist "symbols_master.json" (echo [OK] symbols_master.json) else (echo [INFO] symbols_master.json missing - ใช้ลิสต์ใน FXCON5)
if not exist "diffEq_forex.py" (echo [WARNING] diffEq_forex.py missing) else (echo [OK] diffEq_forex.py)
if not exist "quantum_forex_engine.py" (echo [WARNING] quantum_forex_engine.py missing) else (echo [OK] quantum_forex_engine.py)
if not exist "quantum_all_indicators.py" (echo [WARNING] quantum_all_indicators.py missing) else (echo [OK] quantum_all_indicators.py)

:: [v3.2] แก้ bug เดิม: โฟลเดอร์นี้มี diagnostic_v5.py ไม่มี diagnostic_fx5.py
:: เดิมเลยเข้าเงื่อนไข skip → หน้าต่าง Diagnostic ไม่เคยเปิดเลย
set "DIAG_FILE="
if exist "diagnostic_v5.py" (set "DIAG_FILE=diagnostic_v5.py" & echo [OK] diagnostic_v5.py) else if exist "diagnostic_fx5.py" (set "DIAG_FILE=diagnostic_fx5.py" & echo [OK] diagnostic_fx5.py) else (echo [WARNING] ไม่พบ diagnostic_v5.py / diagnostic_fx5.py - skip)

:: Dashboard HTML
set "DASHBOARD_HTML_FOUND="
if exist "%DASHBOARD_HTML%" (set "DASHBOARD_HTML_FOUND=1" & echo [OK] %DASHBOARD_HTML%) else if exist "Dashboard.html" (set "DASHBOARD_HTML=Dashboard.html" & set "DASHBOARD_HTML_FOUND=1" & echo [OK] Dashboard.html) else (echo [WARNING] No dashboard HTML)

if "%MISSING_CRITICAL%"=="1" (
    echo.
    echo =============================================
    echo   MISSING CRITICAL FILES - ABORT
    echo =============================================
    pause
    exit /b 1
)

:: 7. Kill previous instances by WINDOWTITLE
echo.
echo Cleaning previous instances...
taskkill /F /FI "WINDOWTITLE eq FX5 Dashboard*" >nul 2>&1
taskkill /F /FI "WINDOWTITLE eq FX5 EA*" >nul 2>&1
taskkill /F /FI "WINDOWTITLE eq FX5 AI Hub*" >nul 2>&1
taskkill /F /FI "WINDOWTITLE eq FX5 Diagnostic*" >nul 2>&1
taskkill /F /FI "WINDOWTITLE eq FX5 Scanner*" >nul 2>&1
taskkill /F /FI "WINDOWTITLE eq FX5 Local AI*" >nul 2>&1
taskkill /F /FI "WINDOWTITLE eq FX5 HTTP*" >nul 2>&1
taskkill /F /FI "WINDOWTITLE eq FX5 Control*" >nul 2>&1
timeout /t 1 >nul

:: Also kill by port just in case (แม่นยำขึ้น: เฉพาะ LISTENING และพอร์ตตรง)
if "%KILL_PORT_PROCESSES%"=="1" (
    for %%p in (%HTTP_PORT% %WS_PORT_DATA% %WS_PORT_CMD% %CONTROL_PORT%) do (
        for /f "tokens=5" %%a in ('netstat -ano ^| findstr /R /C:":%%p " ^| findstr /I "LISTENING"') do (
            taskkill /PID %%a /F >nul 2>&1
        )
    )
)

:: 8. Launch services
echo.
:: ---- [v3.6] Dashboard.html ใช้ ws://127.0.0.1:9106 เมื่อเปิดหน้าจากพอร์ต 9105
:: (local install) — ตั้ง env ให้ server ฟัง 9106/9182 ตรงกับหน้า Dashboard
:: หลีกเลี่ยง 9006/8782 ที่ Docker mpn-dashboard ใช้อยู่
set "MPN_WS_DATA_PORT=%WS_PORT_DATA%"
set "MPN_WS_CMD_PORT=%WS_PORT_CMD%"
set "FX5_HTTP_PORT=%HTTP_PORT%"
set "FX5_CONTROL_PORT=%CONTROL_PORT%"
:: instance 1: FX5_EA magic 654321 ใช้ FXCON5.py
set "FX5_DASH_CONFIG=FXCON5.py"
echo Starting Dashboard WebSocket Server (ports %WS_PORT_DATA%/%WS_PORT_CMD%)...
start "FX5 Dashboard Server" cmd /k python -u dashboard_server_v5.py
timeout /t 3 >nul

:: ---- [v3.2] Local AI server - เสริม สำหรับเทส ai_bridge แบบ local port 8080 ----
if "%RUN_LOCAL_AI%"=="1" if exist "local_ai_server.py" echo Starting Local AI Server - port 8080...
if "%RUN_LOCAL_AI%"=="1" if exist "local_ai_server.py" start "FX5 Local AI" cmd /k python -u local_ai_server.py
if "%RUN_LOCAL_AI%"=="1" if exist "local_ai_server.py" timeout /t 2 >nul

:: ---- [v3.2] FX5 EA - MPN trading engine + AI bridge - แทน FX5.py เดิม ----
echo Starting FX5 EA - MultiMarket [%EA_FILE%]...
tasklist /FI "IMAGENAME eq terminal64.exe" 2>nul | find /I "terminal64.exe" >nul
if errorlevel 1 echo [WARNING] MT5 Terminal ยังไม่เปิด - %EA_FILE% จะปิดตัวเองทันที เปิด MT5 แล้วรัน launcher ใหม่
set "MPN_SKIP_STARTUP_SLTP=%SKIP_STARTUP_SLTP%"
start "FX5 EA - MultiMarket" cmd /k python -u "%EA_FILE%"
timeout /t 2 >nul

:: ---- [v3.2] AI Hub - AI_EA.py สรุประบบ + ให้คะแนนทุก symbol - ใช้หา BUG ----
if exist "%AI_HUB%" echo Starting AI Hub [%AI_HUB%]...
if exist "%AI_HUB%" start "FX5 AI Hub" cmd /k python -u "%AI_HUB%" %AI_HUB_ARGS%
if exist "%AI_HUB%" timeout /t 2 >nul

:: ---- [v3.2] Diagnostic - แก้ชื่อไฟล์เป็น diagnostic_v5.py ที่มีจริง ----
if defined DIAG_FILE echo Starting Diagnostic [%DIAG_FILE%]...
if defined DIAG_FILE start "FX5 Diagnostic Monitor" cmd /k python -u "%DIAG_FILE%"
if defined DIAG_FILE timeout /t 2 >nul

:: ---- [v3.2] Most Active Scanner self-test - Realtime VALUE + VOLUME ----
if "%RUN_SCANNER_TEST%"=="1" if exist "most_active_scanner.py" echo Starting Most Active Scanner self-test...
if "%RUN_SCANNER_TEST%"=="1" if exist "most_active_scanner.py" start "FX5 Scanner Test" cmd /k python -u most_active_scanner.py
if "%RUN_SCANNER_TEST%"=="1" if exist "most_active_scanner.py" timeout /t 2 >nul

:: ---- [v3.4] Control server for Dashboard Start/Stop/Status ----
echo Starting FX5 Control Server (port %CONTROL_PORT%)...
start "FX5 Control" cmd /k python -u fx5_control_server.py
timeout /t 1 >nul

echo Starting HTTP Server...
start "FX5 HTTP Server" cmd /k python -m http.server %HTTP_PORT%
timeout /t 1 >nul

:: เปิด diagnostic_v5 folder ถ้ามี (ไม่สร้างใหม่)
if exist "diagnostic_v5" (
    echo [INFO] Opening diagnostic_v5 folder...
    start "" explorer "diagnostic_v5"
    echo %DATE% %TIME% - Opened diagnostic_v5 >> "%LOG_FILE%"
)

:: Auto open browser
timeout /t 2 >nul
if defined DASHBOARD_HTML_FOUND start "" "http://localhost:%HTTP_PORT%/%DASHBOARD_HTML%"

:: ---- [v3.5] Health check: รอจนกว่า Dashboard/HTTP/Control จะฟังพอร์ตจริง ----
echo.
echo Waiting for services to start (max %HEALTH_WAIT_SECONDS%s per service)...
call :wait_port %WS_PORT_DATA% %HEALTH_WAIT_SECONDS%
if errorlevel 1 (set "WS_READY=DOWN") else (set "WS_READY=UP")
call :wait_port %HTTP_PORT% %HEALTH_WAIT_SECONDS%
if errorlevel 1 (set "HTTP_READY=DOWN") else (set "HTTP_READY=UP")
call :wait_port %CONTROL_PORT% %HEALTH_WAIT_SECONDS%
if errorlevel 1 (set "CONTROL_READY=DOWN") else (set "CONTROL_READY=UP")
echo   Dashboard WS : %WS_READY%
echo   HTTP server  : %HTTP_READY%
echo   Control API  : %CONTROL_READY%
echo %DATE% %TIME% - Health: WS=%WS_READY% HTTP=%HTTP_READY% CONTROL=%CONTROL_READY% >> "%LOG_FILE%"

:: 9. Summary
echo.
echo =============================================
echo   ALL SYSTEMS STARTED
echo =============================================
echo.
if defined DASHBOARD_HTML_FOUND (
    echo   - Dashboard : http://localhost:%HTTP_PORT%/%DASHBOARD_HTML%  [HTTP %HTTP_READY%]
) else (
    echo   - Dashboard : Not available
)
echo   - Data WS   : ws://localhost:%WS_PORT_DATA%  [%WS_READY%]
echo   - Command WS: ws://localhost:%WS_PORT_CMD%
echo   - Control API: http://localhost:%CONTROL_PORT%/status  [%CONTROL_READY%]
echo   - FX5 EA    : %EA_FILE% running - MPN SMC + AI bridge
echo   - AI Hub    : %AI_HUB% สรุประบบ + คะแนน FX5 ทุก symbol
echo   - Diagnostic: %DIAG_FILE%
echo   - Test mode : MPN_SKIP_STARTUP_SLTP=%SKIP_STARTUP_SLTP% - 1=ข้าม SL/TP เริ่มต้น, 0=เดินจริง
echo.
echo   Log: %LOG_FILE%
echo   ปิดหน้าต่างแต่ละอันเพื่อหยุดระบบ
echo =============================================
pause
exit /b 0

:: ============================================================
:: Helper: wait until a TCP port is LISTENING
::   %1 = port, %2 = timeout seconds
:: ============================================================
:wait_port
set "_wp_port=%~1"
set /a "_wp_left=%~2"
:wait_port_loop
netstat -ano 2>nul | findstr /R /C:":%_wp_port% " | findstr /I "LISTENING" >nul 2>&1
if not errorlevel 1 exit /b 0
if %_wp_left% LEQ 0 exit /b 1
set /a "_wp_left-=1"
timeout /t 1 >nul
goto :wait_port_loop