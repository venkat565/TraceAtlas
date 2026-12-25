@echo off
cd /d "%~dp0"
echo Open http://127.0.0.1:5051
".venv\Scripts\python.exe" -m flask --app app:create_app run --port 5051
pause
