
@echo off
REM Paths
set "SCRIPT_DIR=%UserProfile%\OneDrive - CalPERS\Documents\CalPERS Automation Release Monitor"
set "PYTHON_EXE=%UserProfile%\AppData\Local\anaconda3\python.exe"

REM Change to script directory
cd /d "%SCRIPT_DIR%"

REM Run the script with the explicit interpreter
"%PYTHON_EXE%" "%SCRIPT_DIR%\release_monitor.py"
