@echo off
title LedCheat Pro
echo ==============================================
echo       Demarrage de LedCheat Pro
echo ==============================================
python main.py
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo Une erreur est survenue lors de l'execution.
    pause
)
