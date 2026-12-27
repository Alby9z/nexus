@echo off
title Quantum Nexus V3
echo Demarrage de Quantum Nexus V3...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Launch-Nexus-V3.ps1"
if errorlevel 1 pause
