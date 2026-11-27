@echo off
rem Mo chuong trinh demo Search-o1 / HedgeGate (nhay dup file nay).
chcp 65001 >nul
cd /d "%~dp0"
set "PY=python"
if exist "%USERPROFILE%\anaconda3\envs\dmml-searcho1\python.exe" set "PY=%USERPROFILE%\anaconda3\envs\dmml-searcho1\python.exe"
if exist "%USERPROFILE%\miniconda3\envs\dmml-searcho1\python.exe" set "PY=%USERPROFILE%\miniconda3\envs\dmml-searcho1\python.exe"
set PYTHONUTF8=1
"%PY%" app.py %*
pause
