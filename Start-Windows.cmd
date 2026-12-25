@echo off
setlocal
cd /d "%~dp0"
set "CHAT_MODEL="
set "EMBED_MODEL="
set "OLLAMA_HOST=http://127.0.0.1:11434"
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if errorlevel 1 goto failed
if not exist ".venv\atlas-ready" (
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto failed
  echo ready > ".venv\atlas-ready"
)
echo 1. Local excerpts - no model needed
echo 2. Ollama - requires ollama pull qwen2.5:1.5b
choice /c 12 /t 10 /d 1 /m "Choose mode"
if errorlevel 2 set "CHAT_MODEL=qwen2.5:1.5b"
echo Open http://127.0.0.1:5050 when the server is running.
".venv\Scripts\python.exe" app.py
if errorlevel 1 goto failed
exit /b
:failed
echo Check Python installation, internet access during setup and port 5050.
pause
