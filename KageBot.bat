@echo off
rem KageBot baslatici (Windows: cift tikla). Depoyu zip olarak indirip actiysan bu dosya yeterli.
chcp 65001 >nul
title KageBot
cd /d "%~dp0"
where py >nul 2>nul && (py -3 -m kagebot %* & goto :end)
where python >nul 2>nul && (python -m kagebot %* & goto :end)
echo.
echo  [!] Python bulunamadi.
echo      Hizli kurulum: PowerShell'e su komutu yapistir:
echo      irm https://raw.githubusercontent.com/basriakkaya/kagebot/main/scripts/install.ps1 ^| iex
echo      ya da https://www.python.org/downloads/ (kurarken "Add python.exe to PATH" isaretle)
echo.
:end
pause
