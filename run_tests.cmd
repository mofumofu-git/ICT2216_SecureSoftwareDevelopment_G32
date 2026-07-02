@echo off
setlocal

cd /d "%~dp0"
python -m pytest tests -v

set "test_exit_code=%ERRORLEVEL%"
endlocal & exit /b %test_exit_code%
