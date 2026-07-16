@echo off
REM Regenerate LO PDFs and run geometry comparison
REM Usage:
REM   regenerate.bat                    (regenerate pdf + diff for all tc*.docx)
REM   regenerate.bat tc01_sample        (regenerate + diff for a single test case)
REM   regenerate.bat --pdf-only         (only regenerate PDFs, no diff)
REM   regenerate.bat --diff-only        (only run diff on existing PDFs, no rebuild)

setlocal enabledelayedexpansion

set "SCRIPT_DIR=%~dp0"
for %%i in ("%SCRIPT_DIR%..") do set "LAYOUT_DIFF_ROOT=%%~fi"
set "LIBO_ROOT=%LAYOUT_DIFF_ROOT%\..\libo-core"

set "SOFFICE=%LIBO_ROOT%\instdir\program\soffice.exe"
set "TEST_DOCS=%LAYOUT_DIFF_ROOT%\tests\test_docs"
set "LO_PDF_DIR=%LAYOUT_DIFF_ROOT%\tests\lo_pdf"
set "BASELINE_DIR=%LAYOUT_DIFF_ROOT%\tests\baseline"
set "REPORT_DIR=%LAYOUT_DIFF_ROOT%\tests\reports"

set "PDF_ONLY=0"
set "DIFF_ONLY=0"
set "TARGET="

:parse_args
if "%~1"=="" goto :done_parsing
if /i "%~1"=="--pdf-only" (
    set "PDF_ONLY=1"
    shift
    goto :parse_args
)
if /i "%~1"=="--diff-only" (
    set "DIFF_ONLY=1"
    shift
    goto :parse_args
)
set "TARGET=%~1"
shift
goto :parse_args
:done_parsing

if not exist "%SOFFICE%" (
    echo [ERROR] soffice.exe not found: %SOFFICE%
    echo [INFO] Run 'build\build_lo.bat' first to compile LibreOffice.
    exit /b 1
)

REM ── Step 1: Generate LO PDFs ──────────────────────────────────────────
if %DIFF_ONLY% equ 1 goto :diff

echo.
echo ======================================================================
echo  Step 1: Generate LO PDFs
echo ======================================================================

if not exist "%LO_PDF_DIR%" mkdir "%LO_PDF_DIR%"

REM Kill running soffice first
taskkill /f /im soffice.exe /im soffice.bin 2>nul
timeout /t 2 /nobreak >nul

REM Fresh user profile so document settings / font metric changes are not masked
set "LO_PROFILE=%LAYOUT_DIFF_ROOT%\tmp_lo_profile"
if not exist "%LO_PROFILE%" mkdir "%LO_PROFILE%"
set "UserInstallation=file:///%LO_PROFILE:\=/%"

if not "%TARGET%"=="" (
    set "DOCX=%TEST_DOCS%\%TARGET%.docx"
    if not exist "!DOCX!" (
        echo [ERROR] Test doc not found: !DOCX!
        exit /b 1
    )
    echo [INFO] Exporting: !DOCX!
    set "SAL_DISABLE_OPENCL=1"
    set "SAL_USE_VCLPLUGIN=svp"
    "%SOFFICE%" --headless --norestore --nofirststartwizard ^
        --convert-to pdf --outdir "%LO_PDF_DIR%" "!DOCX!"
    if %errorlevel% neq 0 (
        echo [ERROR] PDF export failed for %TARGET%
    ) else (
        REM Rename to tcXX_name.pdf if soffice used the docx stem
        if exist "%LO_PDF_DIR%\%TARGET%.pdf" (
            echo [OK] %LO_PDF_DIR%\%TARGET%.pdf
        ) else (
            echo [WARN] Expected %LO_PDF_DIR%\%TARGET%.pdf not found — check output
        )
    )
) else (
    for %%f in ("%TEST_DOCS%\tc*.docx") do (
        set "DOCX=%%f"
        set "NAME=%%~nf"
        echo [INFO] Exporting: !NAME!.docx
        set "SAL_DISABLE_OPENCL=1"
        set "SAL_USE_VCLPLUGIN=svp"
        "%SOFFICE%" --headless --norestore --nofirststartwizard ^
            --convert-to pdf --outdir "%LO_PDF_DIR%" "%%f"
        if !errorlevel! neq 0 (
            echo [ERROR] PDF export failed for !NAME!
        )
        REM soffice names PDF after the docx stem
        if exist "%LO_PDF_DIR%\!NAME!.pdf" (
            echo [OK] %LO_PDF_DIR%\!NAME!.pdf
        )
    )
)

echo.
echo [DONE] PDF generation complete.

if %PDF_ONLY% equ 1 goto :end

REM ── Step 2: Run geometry comparison ────────────────────────────────────
:diff
echo.
echo ======================================================================
echo  Step 2: Geometry Comparison
echo ======================================================================

if not exist "%REPORT_DIR%" mkdir "%REPORT_DIR%"

if not "%TARGET%"=="" (
    set "BASELINE=%BASELINE_DIR%\%TARGET%_ms.pdf"
    set "CANDIDATE=%LO_PDF_DIR%\%TARGET%.pdf"
    set "REPORT=%REPORT_DIR%\%TARGET%"

    if not exist "!BASELINE!" (
        echo [SKIP] %TARGET%: no baseline PDF at !BASELINE!
        goto :end
    )
    if not exist "!CANDIDATE!" (
        echo [SKIP] %TARGET%: no LO PDF at !CANDIDATE!
        goto :end
    )

    echo [INFO] Comparing: %TARGET%
    set "DOCX=%TEST_DOCS%\%TARGET%.docx"
    if exist "!DOCX!" (
        python "%LAYOUT_DIFF_ROOT%\src\pdf_geometry_extractor.py" ^
            --baseline "!BASELINE!" ^
            --candidate "!CANDIDATE!" ^
            --tolerance 0.5 ^
            --docx "!DOCX!" ^
            --output "!REPORT!"
    ) else (
        python "%LAYOUT_DIFF_ROOT%\src\pdf_geometry_extractor.py" ^
            --baseline "!BASELINE!" ^
            --candidate "!CANDIDATE!" ^
            --tolerance 0.5 ^
            --output "!REPORT!"
    )
    echo [OK] Reports: !REPORT!.json, !REPORT!.csv, !REPORT!.html
) else (
    for %%f in ("%TEST_DOCS%\tc*.docx") do (
        set "NAME=%%~nf"
        set "BASELINE=%BASELINE_DIR%\!NAME!_ms.pdf"
        set "CANDIDATE=%LO_PDF_DIR%\!NAME!.pdf"
        set "REPORT=%REPORT_DIR%\!NAME!"
        set "DOCX=%%f"

        if not exist "!BASELINE!" (
            echo [SKIP] !NAME!: no baseline
        ) else if not exist "!CANDIDATE!" (
            echo [SKIP] !NAME!: no LO PDF
        ) else (
            echo [INFO] Comparing: !NAME!
            python "%LAYOUT_DIFF_ROOT%\src\pdf_geometry_extractor.py" ^
                --baseline "!BASELINE!" ^
                --candidate "!CANDIDATE!" ^
                --tolerance 0.5 ^
                --docx "!DOCX!" ^
                --output "!REPORT!"
            echo [OK] Reports: !REPORT!.json, !REPORT!.csv, !REPORT!.html
        )
    )
)

echo.
echo [DONE] All comparisons complete.
echo Reports: %REPORT_DIR%\

:end
endlocal
