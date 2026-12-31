@echo off
setlocal
set "PYTHON_EXE="

if defined VIRTUAL_ENV if exist "%VIRTUAL_ENV%\Scripts\python.exe" set "PYTHON_EXE=%VIRTUAL_ENV%\Scripts\python.exe"
if not defined PYTHON_EXE if exist "%~dp0..\.venv\Scripts\python.exe" set "PYTHON_EXE=%~dp0..\.venv\Scripts\python.exe"
if not defined PYTHON_EXE if exist "%~dp0..\..\.venv\Scripts\python.exe" set "PYTHON_EXE=%~dp0..\..\.venv\Scripts\python.exe"

if defined PYTHON_EXE (
    "%PYTHON_EXE%" "%~dp0..\tools\run_tests.py" %*
) else (
    where py >nul 2>nul
    if not errorlevel 1 (
        py -3 "%~dp0..\tools\run_tests.py" %*
    ) else (
        where python >nul 2>nul
        if not errorlevel 1 (
            python "%~dp0..\tools\run_tests.py" %*
        ) else (
            echo No Python interpreter was found. Install Python 3.10 or later or create D:\Hestia\.venv.
            set "TEST_RC=1"
        )
    )
)

set "TEST_RC=%errorlevel%"
pause
exit /b %TEST_RC%
