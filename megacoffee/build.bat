@echo off
cd /d "%~dp0"
python -m pip install pyinstaller matplotlib
if errorlevel 1 goto fail
python -m PyInstaller --noconfirm --clean --onefile --windowed --name megacoffee --distpath . app.py
if errorlevel 1 goto fail
echo.
echo DONE: megacoffee.exe
pause
exit /b 0
:fail
echo.
echo BUILD FAILED. Please copy the messages above.
pause
exit /b 1
