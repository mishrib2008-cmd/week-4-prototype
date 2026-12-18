@echo off
REM Starts the Week 4 propulsion prototype (Windows). Requires Python 3.11+.
python -m pip install -r requirements.txt
python -m streamlit run app.py
