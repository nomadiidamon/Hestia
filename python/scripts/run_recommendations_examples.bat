@echo off
setlocal
set "PYTHON_EXE="
set "PYTHONPATH=%~dp0..\src;%PYTHONPATH%"
if defined VIRTUAL_ENV if exist "%VIRTUAL_ENV%\Scripts\python.exe" set "PYTHON_EXE=%VIRTUAL_ENV%\Scripts\python.exe"
if not defined PYTHON_EXE if exist "%~dp0..\.venv\Scripts\python.exe" set "PYTHON_EXE=%~dp0..\.venv\Scripts\python.exe"
if not defined PYTHON_EXE if exist "%~dp0..\..\.venv\Scripts\python.exe" set "PYTHON_EXE=%~dp0..\..\.venv\Scripts\python.exe"
if defined PYTHON_EXE (
    "%PYTHON_EXE%" "%~dp0..\..\examples\python\run_recommendations.py" %*
) else (
    where py >nul 2>nul
    if not errorlevel 1 (py -3 "%~dp0..\..\examples\python\run_recommendations.py" %*) else (python "%~dp0..\..\examples\python\run_recommendations.py" %*)
)
set "TEST_RC=%errorlevel%"
pause
exit /b %TEST_RC%
