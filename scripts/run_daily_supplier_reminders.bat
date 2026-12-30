@echo off
REM =========================================================================
REM Billentra ERP / JaisTech - Daily Supplier Payment Reminder Scheduler Task
REM Suitable for Windows Task Scheduler / Desktop Runner
REM =========================================================================

set SCRIPT_DIR=%~dp0
set LIGHTWEIGHT_DEPLOYMENT=True
set DJANGO_SETTINGS_MODULE=khatapro.settings

echo [%DATE% %TIME%] Starting Billentra Automated Daily Supplier Reminders...

if exist "%SCRIPT_DIR%.venv\Scripts\python.exe" (
    "%SCRIPT_DIR%.venv\Scripts\python.exe" "%SCRIPT_DIR%manage.py" run_daily_supplier_reminders %*
) else (
    python "%SCRIPT_DIR%manage.py" run_daily_supplier_reminders %*
)

echo [%DATE% %TIME%] Task Completed with Exit Code %ERRORLEVEL%.
exit /b %ERRORLEVEL%
