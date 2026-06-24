@echo off
echo Installing requirements...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install pyinstaller
echo Building CustomShell.exe...
pyinstaller --onefile --noconsole --name CustomShell custom_shell.py
echo.
echo Done. Your EXE is here: dist\CustomShell.exe
pause
