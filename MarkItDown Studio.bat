@echo off
REM Double-click to open MarkItDown Studio. No PowerShell needed.
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" "MarkItDown Studio.py"
) else if exist "%USERPROFILE%\.venv\Scripts\pythonw.exe" (
    start "" "%USERPROFILE%\.venv\Scripts\pythonw.exe" "MarkItDown Studio.py"
) else (
    start "" pythonw "MarkItDown Studio.py"
)
