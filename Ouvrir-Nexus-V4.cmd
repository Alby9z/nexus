@echo off
title Quantum Nexus V4
echo Demarrage de Quantum Nexus V4...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Launch-Nexus-V4.ps1"
if errorlevel 1 pause
