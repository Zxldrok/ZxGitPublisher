@echo off
title GitPublisher - Zxldrok
echo [1/2] Installation des dependances...
python -m pip install -r requirements.txt --quiet
echo [2/2] Lancement de GitPublisher...
python app.py
pause
