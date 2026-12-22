@echo off
title The test tank
python "%~dp0tools\try_tank.py" --go
if errorlevel 1 pause
