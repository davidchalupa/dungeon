@echo off
setlocal EnableDelayedExpansion

set "PYTHON_CMD="

for %%C in ("py -3" "python3" "python") do (
    if not defined PYTHON_CMD (
        %%~C --version >nul 2>nul
        if !errorlevel! equ 0 set "PYTHON_CMD=%%~C"
    )
)

if not defined PYTHON_CMD (
    for /f "delims=" %%P in ('dir /b /ad /o-n "%LOCALAPPDATA%\Programs\Python\Python*" 2^>nul') do (
        if not defined PYTHON_CMD (
            if exist "%LOCALAPPDATA%\Programs\Python\%%P\python.exe" (
                set "PYTHON_CMD="%LOCALAPPDATA%\Programs\Python\%%P\python.exe""
            )
        )
    )
)

if not defined PYTHON_CMD (
    echo Error: No Python interpreter found! >&2
    exit /b 1
)

echo Using: %PYTHON_CMD%
%PYTHON_CMD% -m venv .runvenv
if %errorlevel% neq 0 exit /b %errorlevel%

".runvenv\Scripts\python.exe" -m pip install -r requirements.txt
if %errorlevel% neq 0 exit /b %errorlevel%
