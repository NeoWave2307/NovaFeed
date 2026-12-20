@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
set PYTHONUNBUFFERED=1
echo ===== Run started %date% %time% ===== >> data\pipeline.log
".venv\Scripts\python.exe" pipeline.py >> data\pipeline.log 2>&1
echo ===== Run finished %date% %time% ===== >> data\pipeline.log
copy /Y data\feed.json frontend\public\feed.json >nul