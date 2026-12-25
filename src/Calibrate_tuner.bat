@echo off
cd /d "%~dp0"
python calibrate_tuner.py
if errorlevel 1 pause
