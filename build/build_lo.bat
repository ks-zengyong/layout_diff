@echo off
REM Build LibreOffice Writer module for layout regression testing
REM Location: layout_diff/build/
REM Usage:
REM   build_lo.bat              (build Writer + related modules: sw writerfilter vcl oox)
REM   build_lo.bat sw           (build single module)
REM   build_lo.bat full          (full LO build — very slow, use sparingly)
REM
REM After build, you can regenerate LO PDF for comparison:
REM   scripts\export_lo_pdf.bat (or see regenerate_pdf.bat)

setlocal enabledelayedexpansion

set "START_TIME=%time%"

set "SCRIPT_DIR=%~dp0"
REM layout_diff/build/ -> layout_diff/ -> libo-core
for %%i in ("%SCRIPT_DIR%..\..\libo-core") do set "LIBO_ROOT=%%~fi"

REM ── Find bash.exe from git ─────────────────────────────────────────────
set "GIT_BASH="
for /f "delims=" %%g in ('where git.exe 2^>nul') do (
    if not defined GIT_BASH (
        for %%r in ("%%~dpg..") do set "GIT_ROOT=%%~fr"
        if exist "!GIT_ROOT!\bin\bash.exe" set "GIT_BASH=!GIT_ROOT!\bin\bash.exe"
    )
)
if not defined GIT_BASH (
    echo [ERROR] bash.exe not found under git installation directory
    exit /b 1
)
echo [INFO] Using bash: %GIT_BASH%

REM ── Build log ──────────────────────────────────────────────────────────
if not exist "%LAYOUT_DIFF_ROOT%\build\logs" mkdir "%LAYOUT_DIFF_ROOT%\build\logs"
for /f "tokens=1-3 delims=/- " %%a in ("%date%") do set "LOGDATE=%%a%%b%%c"
for /f "tokens=1-2 delims=: " %%a in ("%time%") do set "LOGTIME=%%a%%b"
set "BUILD_LOG=%LAYOUT_DIFF_ROOT%\build\logs\build_%LOGDATE%_%LOGTIME%.log"
set "TARGET_EXE=%LIBO_ROOT%\instdir\program\soffice.exe"

REM ── Pre-build info ─────────────────────────────────────────────────────
if exist "%TARGET_EXE%" (
    for %%f in ("%TARGET_EXE%") do set "OLD_TIMESTAMP=%%~tf"
    echo [INFO] Existing target: %TARGET_EXE%
    echo [INFO] Last modified: !OLD_TIMESTAMP!
) else (
    set "OLD_TIMESTAMP="
    echo [INFO] No existing target found
)

REM ── Kill running soffice ───────────────────────────────────────────────
echo [INFO] Killing existing soffice processes...
taskkill /f /im soffice.exe /im soffice.bin 2>nul
taskkill /f /im swriter.exe /im scalc.exe /im simpress.exe /im sdraw.exe 2>nul

REM ── Determine build target ─────────────────────────────────────────────
if "%~1"=="" (
    REM Default: build the Writer-layout-relevant modules
    set "MAKE_CMD=make sw writerfilter vcl oox"
    echo [INFO] Building Writer-layout modules: sw writerfilter vcl oox
) else if /i "%~1"=="full" (
    set "MAKE_CMD=make"
    echo [INFO] Full LibreOffice build...
) else (
    set "MAKE_CMD=make %1"
    echo [INFO] Building module: %1
)

echo [INFO] LIBO_ROOT=%LIBO_ROOT%
echo [INFO] Command: %MAKE_CMD%
echo [INFO] Build start time: %START_TIME%
echo [INFO] Log file: %BUILD_LOG%

REM Convert Windows paths to Unix format for bash
set "LIBO_ROOT_UNIX=%LIBO_ROOT:\=/%"
set "BUILD_LOG_UNIX=%BUILD_LOG:\=/%"

REM ── Execute build ──────────────────────────────────────────────────────
"%GIT_BASH%" -c "cd '%LIBO_ROOT_UNIX%' && %MAKE_CMD% 2>&1 | tee '%BUILD_LOG_UNIX%'"

set "EXIT_CODE=%errorlevel%"
echo [INFO] Make exit code: %EXIT_CODE%

REM ── Post-build verification ────────────────────────────────────────────
set "BUILD_COMPLETED=0"
set "TARGET_UPDATED=0"

if exist "%BUILD_LOG%" (
    findstr /i "Built target" "%BUILD_LOG%" >nul && set "BUILD_COMPLETED=1"
    findstr /i "100%.*Built" "%BUILD_LOG%" >nul && set "BUILD_COMPLETED=1"
    findstr /i "\[3/3\]" "%BUILD_LOG%" >nul && set "BUILD_COMPLETED=1"
    findstr /i "Build succeeded" "%BUILD_LOG%" >nul && set "BUILD_COMPLETED=1"
)

if exist "%TARGET_EXE%" (
    echo [INFO] Target exists: %TARGET_EXE%
    for %%f in ("%TARGET_EXE%") do set "NEW_TIMESTAMP=%%~tf"
    echo [INFO] New modified time: !NEW_TIMESTAMP!

    if defined OLD_TIMESTAMP (
        echo [INFO] Old modified time: !OLD_TIMESTAMP!
        REM simple string compare — if timestamps differ, it was re-linked
        if not "!NEW_TIMESTAMP!"=="!OLD_TIMESTAMP!" (
            set "TARGET_UPDATED=1"
            echo [INFO] Target timestamp updated
        ) else (
            echo [WARNING] Target timestamp NOT updated - may be using old build
        )
    ) else (
        set "TARGET_UPDATED=1"
        echo [INFO] New target created
    )
) else (
    echo [ERROR] Target not found: %TARGET_EXE%
)

echo.
echo [INFO] Build completed flag: !BUILD_COMPLETED!
echo [INFO] Target updated flag: !TARGET_UPDATED!

if !BUILD_COMPLETED! equ 1 if !TARGET_UPDATED! equ 1 (
    echo [OK] Build completed successfully
    exit /b 0
) else (
    if !EXIT_CODE! neq 0 (
        echo [ERROR] Build failed with exit code: !EXIT_CODE!
    ) else (
        echo [ERROR] Build incomplete - missing completion markers or target not updated
        if !BUILD_COMPLETED! equ 0 (
            echo [ERROR] - Build completion marker not found in log
        )
        if !TARGET_UPDATED! equ 0 (
            echo [ERROR] - Target file not updated or not found
        )
    )
    exit /b 1
)
