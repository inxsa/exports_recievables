REM Add Python user scripts path temporarily to avoid warnings
set "PATH=%APPDATA%\Python\Python311\Scripts;%PATH%"
python -m venv .venv
call .venv\Scripts\activate
pip install -r requirements.txt --no-warn-script-location
streamlit run app.py
