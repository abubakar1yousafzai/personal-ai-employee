@echo off
echo ============================================
echo    AI Employee - Stopping All Watchers
echo ============================================
echo.

echo [2026-04-09 22:33:17] Stopping watcher windows...
taskkill /FI "WINDOWTITLE eq AI Employee - Gmail Watcher" /T /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq AI Employee - Orchestrator" /T /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq AI Employee - Update Dashboard" /T /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq AI Employee - Whatsapp Watcher" /T /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq AI Employee - File Watcher" /T /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq AI Employee - Linkedin Poster" /T /F >nul 2>&1
wmic process where "name='python.exe'" get commandline | findstr /i "D:\Hackathon-Projects\Hackathon-0\AI_Employee_Vault\AI_Employee" >nul 2>&1 && taskkill /IM python.exe /F >nul 2>&1

echo [2026-04-09 22:33:17] Cleaning up VBScript runners...
taskkill /FI "IMAGENAME eq wscript.exe" /F >nul 2>&1

echo.
echo ============================================
echo    All watchers stopped!
echo ============================================
echo.
pause
