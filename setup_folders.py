import os

# Auto-detect Windows username
try:
    username = os.getlogin()
except Exception:
    username = os.environ.get('USERNAME', 'Unknown')

# Base directory for AI_Employee
base_dir = os.path.dirname(os.path.abspath(__file__))

# Folders to create
folders = [
    "Needs_Action",
    "Done",
    "Inbox",
    "Plans",
    "Logs",
    "Pending_Approval",
    "Approved",
    "Rejected",
    "Accounting"
]

# Create each folder
for folder in folders:
    folder_path = os.path.join(base_dir, folder)
    if not os.path.exists(folder_path):
        os.makedirs(folder_path)
        print(f"Created: {folder}")
    else:
        print(f"Already exists: {folder}")

# Print full path
print(f"\nAI_Employee location: {base_dir}")
print("\nSetup Complete!")
