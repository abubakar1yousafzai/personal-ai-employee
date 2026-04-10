import os
from datetime import datetime

# Paths
NEEDS_ACTION_FOLDER = r"D:\Hackathon-Projects\Hackathon-0\AI_Employee_Vault\AI_Employee\Needs_Action"
DONE_FOLDER = r"D:\Hackathon-Projects\Hackathon-0\AI_Employee_Vault\AI_Employee\Done"
DASHBOARD_PATH = r"D:\Hackathon-Projects\Hackathon-0\AI_Employee_Vault\AI_Employee\Dashboard.md"


def count_files(folder_path):
    """Count files in a folder."""
    if not os.path.exists(folder_path):
        return 0
    return len([f for f in os.listdir(folder_path) if os.path.isfile(os.path.join(folder_path, f))])


def get_most_recent_file(folder_path):
    """Get the most recent filename based on modification time."""
    if not os.path.exists(folder_path):
        return "None"
    files = [f for f in os.listdir(folder_path) if os.path.isfile(os.path.join(folder_path, f))]
    if not files:
        return "None"
    files_with_mtime = [(f, os.path.getmtime(os.path.join(folder_path, f))) for f in files]
    files_with_mtime.sort(key=lambda x: x[1], reverse=True)
    return files_with_mtime[0][0]


def update_dashboard():
    """Update the Dashboard.md file with current stats."""
    # Get current date and time
    now = datetime.now()
    current_date = now.strftime("%Y-%m-%d")
    current_datetime = now.strftime("%Y-%m-%d %H:%M:%S")

    # Count files
    tasks_pending = count_files(NEEDS_ACTION_FOLDER)
    tasks_done = count_files(DONE_FOLDER)

    # Get most recent filename
    recent_activity = get_most_recent_file(NEEDS_ACTION_FOLDER)

    # Read current dashboard
    with open(DASHBOARD_PATH, 'r', encoding='utf-8') as f:
        content = f.read()

    # Update front matter
    import re
    content = re.sub(
        r'last_updated: .*',
        f'last_updated: {current_date}',
        content
    )

    # Update Last Check
    content = re.sub(
        r'- Last Check: .*',
        f'- Last Check: {current_datetime}',
        content
    )

    # Update Pending Actions
    content = re.sub(
        r'- Pending Actions: \d+',
        f'- Pending Actions: {tasks_pending}',
        content
    )

    # Update Recent Activity
    content = re.sub(
        r'## Recent Activity\n- .*',
        f'## Recent Activity\n- {recent_activity}',
        content
    )

    # Update Files Detected Today
    content = re.sub(
        r'\| Files Detected Today \| \d+ \|',
        f'| Files Detected Today | {tasks_pending} |',
        content
    )

    # Update Tasks Pending
    content = re.sub(
        r'\| Tasks Pending \| \d+ \|',
        f'| Tasks Pending | {tasks_pending} |',
        content
    )

    # Update Tasks Done
    content = re.sub(
        r'\| Tasks Done \| \d+ \|',
        f'| Tasks Done | {tasks_done} |',
        content
    )

    # Write updated dashboard
    with open(DASHBOARD_PATH, 'w', encoding='utf-8') as f:
        f.write(content)

    # Print updated content
    print("=== Updated Dashboard.md ===")
    print(content)


if __name__ == "__main__":
    update_dashboard()
