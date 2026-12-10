@echo off
setlocal
cd /d "%~dp0"
python tools\tc_target_mode.py toggle
echo.
pause
