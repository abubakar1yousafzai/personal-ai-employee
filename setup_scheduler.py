"""
Setup Scheduler for AI Employee
Creates Windows Task Scheduler tasks and batch files for auto-start.
"""

import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

# Auto-detect base path
BASE_DIR = Path(__file__).parent
PYTHON_EXE = sys.executable  # Uses current Python interpreter

# Scripts to schedule
SCRIPTS = {
    "AI_Employee_Gmail_Watcher": "gmail_watcher.py",
    "AI_Employee_Orchestrator": "orchestrator.py",
    "AI_Employee_Dashboard_Update": "update_dashboard.py",
}


def get_timestamp():
    """Return current timestamp in readable format."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def task_exists(task_name):
    """Check if a scheduled task already exists."""
    try:
        result = subprocess.run(
            ["schtasks", "/query", "/tn", task_name],
            capture_output=True,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        return result.returncode == 0
    except Exception:
        return False


def delete_task(task_name):
    """Delete an existing scheduled task."""
    try:
        subprocess.run(
            ["schtasks", "/delete", "/tn", task_name, "/f"],
            capture_output=True,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        return True
    except Exception as e:
        print(f"[{get_timestamp()}] Warning: Could not delete task {task_name}: {e}")
        return False


def create_task(task_name, script_name, schedule_type, extra_args=None):
    """
    Create a Windows Scheduled Task.

    Args:
        task_name: Name of the task in Task Scheduler
        script_name: Python script filename
        schedule_type: "onstart" for startup, "minute" for recurring
        extra_args: Additional schtasks arguments (e.g., /mo for modifier)
    """
    script_path = BASE_DIR / script_name

    if not script_path.exists():
        print(f"[{get_timestamp()}] ERROR: Script not found: {script_path}")
        return False

    # Create a short .bat wrapper to keep /tr value under 261 chars
    short_bat_name = f"_run_{script_name.replace('.py', '')}.bat"
    short_bat_path = BASE_DIR / short_bat_name
    bat_wrapper = f'@echo off\n"{PYTHON_EXE}" "{script_path}"\n'
    with open(short_bat_path, "w", encoding="utf-8") as f:
        f.write(bat_wrapper)

    # Build the command using short batch file path
    cmd = [
        "schtasks",
        "/create",
        "/tn", task_name,
        "/tr", f'"{short_bat_path}"',
        "/sc", schedule_type,
        "/f",
    ]

    if extra_args:
        cmd.extend(extra_args)

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )

        if result.returncode == 0:
            print(f"[{get_timestamp()}] Task created: {task_name} ✅")
            return True
        else:
            print(f"[{get_timestamp()}] ERROR creating task {task_name}:")
            # Show first line of error only (schtasks can be verbose)
            err_msg = result.stderr.strip().split("\n")[0]
            print(f"  {err_msg}")
            print(f"[{get_timestamp()}] TIP: Run this script as Administrator to fix access errors.")
            return False

    except Exception as e:
        print(f"[{get_timestamp()}] EXCEPTION creating task {task_name}: {e}")
        return False


def create_start_batch_file():
    """Create start_ai_employee.bat to manually start all watchers."""
    bat_path = BASE_DIR / "start_ai_employee.bat"

    bat_content = f"""@echo off
echo ============================================
echo    AI Employee - Starting All Watchers
echo ============================================
echo.

echo [{get_timestamp()}] Starting Gmail Watcher...
start "AI Employee - Gmail Watcher" /min cmd /c "{PYTHON_EXE}" "{BASE_DIR / 'gmail_watcher.py'}"
timeout /t 2 /nobreak >nul

echo [{get_timestamp()}] Starting Orchestrator...
start "AI Employee - Orchestrator" /min cmd /c "{PYTHON_EXE}" "{BASE_DIR / 'orchestrator.py'}"
timeout /t 2 /nobreak >nul

echo [{get_timestamp()}] Starting Dashboard Update...
start "AI Employee - Dashboard Update" /min cmd /c "{PYTHON_EXE}" "{BASE_DIR / 'update_dashboard.py'}"
timeout /t 2 /nobreak >nul

echo.
echo ============================================
echo    All watchers started! (windows minimized)
echo    Close each window to stop individual watchers
echo ============================================
echo.
pause
"""

    try:
        with open(bat_path, "w", encoding="utf-8") as f:
            f.write(bat_content)
        print(f"[{get_timestamp()}] Batch file created: start_ai_employee.bat ✅")
        return True
    except Exception as e:
        print(f"[{get_timestamp()}] ERROR creating start batch file: {e}")
        return False


def create_stop_batch_file():
    """Create stop_ai_employee.bat to stop all running Python scripts."""
    bat_path = BASE_DIR / "stop_ai_employee.bat"

    scripts_to_stop = ["gmail_watcher.py", "orchestrator.py", "update_dashboard.py",
                       "whatsapp_watcher.py", "file_watcher.py", "linkedin_poster.py"]

    # Build taskkill commands for each script
    kill_commands = []
    for script in scripts_to_stop:
        # Kill by window title (matches the start batch file titles)
        task_name = script.replace(".py", "").replace("_", " ").title()
        kill_commands.append(
            f'taskkill /FI "WINDOWTITLE eq AI Employee - {task_name}" /T /F >nul 2>&1'
        )

    # Also kill any remaining Python processes running our specific scripts
    kill_commands.append(
        f'wmic process where "name=\'python.exe\'" get commandline | findstr /i "{BASE_DIR}" >nul 2>&1 && taskkill /IM python.exe /F >nul 2>&1'
    )

    bat_content = f"""@echo off
echo ============================================
echo    AI Employee - Stopping All Watchers
echo ============================================
echo.

echo [{get_timestamp()}] Stopping watcher windows...
"""
    for cmd in kill_commands:
        bat_content += f"{cmd}\n"

    bat_content += f"""
echo [{get_timestamp()}] Cleaning up VBScript runners...
taskkill /FI "IMAGENAME eq wscript.exe" /F >nul 2>&1

echo.
echo ============================================
echo    All watchers stopped!
echo ============================================
echo.
pause
"""

    try:
        with open(bat_path, "w", encoding="utf-8") as f:
            f.write(bat_content)
        print(f"[{get_timestamp()}] Batch file created: stop_ai_employee.bat ✅")
        return True
    except Exception as e:
        print(f"[{get_timestamp()}] ERROR creating stop batch file: {e}")
        return False


def setup_scheduler():
    """Main setup function - creates all scheduled tasks and batch files."""
    print(f"[{get_timestamp()}] {'=' * 50}")
    print(f"[{get_timestamp()}] AI Employee - Scheduler Setup")
    print(f"[{get_timestamp()}] {'=' * 50}")
    print(f"[{get_timestamp()}] Base directory: {BASE_DIR}")
    print(f"[{get_timestamp()}] Python interpreter: {PYTHON_EXE}")
    print()

    tasks_created = 0
    tasks_failed = 0

    # Task 1: Gmail Watcher - On startup, repeat every 5 minutes
    print(f"[{get_timestamp()}] Creating task: AI_Employee_Gmail_Watcher...")
    if create_task(
        "AI_Employee_Gmail_Watcher",
        "gmail_watcher.py",
        "onstart",
    ):
        tasks_created += 1
    else:
        tasks_failed += 1

    # Task 2: Orchestrator - On system startup
    print(f"[{get_timestamp()}] Creating task: AI_Employee_Orchestrator...")
    if create_task(
        "AI_Employee_Orchestrator",
        "orchestrator.py",
        "onstart",
    ):
        tasks_created += 1
    else:
        tasks_failed += 1

    # Task 3: Dashboard Update - Every 30 minutes
    print(f"[{get_timestamp()}] Creating task: AI_Employee_Dashboard_Update...")
    if create_task(
        "AI_Employee_Dashboard_Update",
        "update_dashboard.py",
        "minute",
        ["/mo", "30"],
    ):
        tasks_created += 1
    else:
        tasks_failed += 1

    print()

    # Create batch files
    if create_start_batch_file():
        pass
    else:
        tasks_failed += 1

    if create_stop_batch_file():
        pass
    else:
        tasks_failed += 1

    print()
    print(f"[{get_timestamp()}] {'=' * 50}")
    print(f"[{get_timestamp()}] Scheduling Setup Complete!")
    print(f"[{get_timestamp()}] Tasks created: {tasks_created}/3")
    print(f"[{get_timestamp()}] Batch files: {'✅' if tasks_failed == 0 else '⚠️ Some failed'}")
    print(f"[{get_timestamp()}] {'=' * 50}")
    print()
    print(f"[{get_timestamp()}] To manually start: run start_ai_employee.bat")
    print(f"[{get_timestamp()}] To stop all: run stop_ai_employee.bat")
    print(f"[{get_timestamp()}] To view tasks: Open Task Scheduler (taskschd.msc)")
    print(f"[{get_timestamp()}] Or run: schtasks /query /fo table | findstr AI_Employee")

    return tasks_failed == 0


if __name__ == "__main__":
    # Check for admin privileges (required for schtasks with SYSTEM)
    try:
        is_admin = os.getuid() == 0
    except AttributeError:
        import ctypes
        is_admin = ctypes.windll.shell32.IsUserAnAdmin() != 0

    if not is_admin:
        print(f"[{get_timestamp()}] WARNING: Not running as administrator.")
        print(f"[{get_timestamp()}] Some tasks may require elevated privileges.")
        print(f"[{get_timestamp()}] Consider running: Right-click -> Run as administrator")
        print()

    success = setup_scheduler()
    sys.exit(0 if success else 1)
