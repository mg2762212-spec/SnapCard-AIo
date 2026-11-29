@echo off
title SnapCard AI
cd /d "%~dp0"
echo Installing required packages...
python -m pip install -r requirements.txt
echo.
echo Starting SnapCard AI...
python app.py
pause
