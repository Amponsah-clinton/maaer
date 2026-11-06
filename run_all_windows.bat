@echo off
setlocal
cd /d "%~dp0"
if defined PYTHON (
  "%PYTHON%" -u src\run_pipeline.py %*
) else (
  python -u src\run_pipeline.py %*
)
exit /b %errorlevel%
