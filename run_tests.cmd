@echo off
setlocal

cd /d "%~dp0"

if not defined FLASK_SECRET_KEY (
    for /f "delims=" %%i in ('python -c "import secrets; print(secrets.token_urlsafe(64))"') do set "FLASK_SECRET_KEY=%%i"
)
if not defined INTERNAL_TOKEN (
    for /f "delims=" %%i in ('python -c "import secrets; print(secrets.token_urlsafe(48))"') do set "INTERNAL_TOKEN=%%i"
)
if not defined DATA_ENCRYPTION_KEY (
    for /f "delims=" %%i in ('python -c "import base64,secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"') do set "DATA_ENCRYPTION_KEY=%%i"
)

python -m pytest tests -v

set "test_exit_code=%ERRORLEVEL%"
endlocal & exit /b %test_exit_code%
