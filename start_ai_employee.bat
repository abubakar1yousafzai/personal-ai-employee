@echo off
echo ============================================
echo    AI Employee - Starting All Watchers
echo ============================================
echo.

echo [2026-04-09 22:33:17] Starting Gmail Watcher...
start "AI Employee - Gmail Watcher" /min cmd /c "C:\Users\INSPIRE COMP\AppData\Local\Programs\Python\Python313\python.exe" "D:\Hackathon-Projects\Hackathon-0\AI_Employee_Vault\AI_Employee\gmail_watcher.py"
timeout /t 2 /nobreak >nul

echo [2026-04-09 22:33:17] Starting Orchestrator...
start "AI Employee - Orchestrator" /min cmd /c "C:\Users\INSPIRE COMP\AppData\Local\Programs\Python\Python313\python.exe" "D:\Hackathon-Projects\Hackathon-0\AI_Employee_Vault\AI_Employee\orchestrator.py"
timeout /t 2 /nobreak >nul

echo [2026-04-09 22:33:17] Starting Dashboard Update...
start "AI Employee - Dashboard Update" /min cmd /c "C:\Users\INSPIRE COMP\AppData\Local\Programs\Python\Python313\python.exe" "D:\Hackathon-Projects\Hackathon-0\AI_Employee_Vault\AI_Employee\update_dashboard.py"
timeout /t 2 /nobreak >nul

echo.
echo ============================================
echo    All watchers started! (windows minimized)
echo    Close each window to stop individual watchers
echo ============================================
echo.
pause
