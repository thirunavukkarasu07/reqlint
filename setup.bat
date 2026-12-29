@echo off
cd /d "%~dp0backend"
python -m venv .venv
call .venv\Scripts\activate.bat
pip install -r requirements.txt
python -m spacy download en_core_web_sm
if not exist .env copy .env.example .env
cd ..\frontend
call npm install
echo Setup done. Now double-click start.bat
pause
