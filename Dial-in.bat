@echo off
rem Starts Dial-in in its own window. Needs Python 3 (no extra packages).
where pyw >nul 2>nul && (start "" pyw -3 "%~dp0app\server.py" & exit /b)
where pythonw >nul 2>nul && (start "" pythonw "%~dp0app\server.py" & exit /b)
echo Dial-in needs Python 3 from https://www.python.org/downloads/
pause
