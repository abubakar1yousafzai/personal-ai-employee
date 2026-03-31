import os
import time
from datetime import datetime
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

# Paths
BASE_DIR = r"D:\Hackathon-Projects\Hackathon-0\AI_Employee_Vault\AI_Employee"
INBOX_DIR = os.path.join(BASE_DIR, "Inbox")
NEEDS_ACTION_DIR = os.path.join(BASE_DIR, "Needs_Action")
LOGS_DIR = os.path.join(BASE_DIR, "Logs")

# Priority keywords
PRIORITY_KEYWORDS = ["urgent", "invoice", "payment", "asap", "help"]

# Track processed files to avoid duplicates
processed_files = set()


def get_priority(filename):
    """Check if filename contains priority keywords."""
    filename_lower = filename.lower()
    for keyword in PRIORITY_KEYWORDS:
        if keyword in filename_lower:
            return "HIGH", keyword
    return "NORMAL", None


def create_action_item(filename, file_size, priority, keyword):
    """Create a .md file in Needs_Action folder."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    action_filename = f"FILE_{filename}_{timestamp}.md"
    action_path = os.path.join(NEEDS_ACTION_DIR, action_filename)
    
    detected_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    size_kb = round(file_size / 1024, 2)
    
    if priority == "HIGH":
        priority_reason = f"HIGH: \"Contains keyword: {keyword}\""
    else:
        priority_reason = "NORMAL: \"No urgent keywords found\""
    
    content = f"""---
type: file_drop
original_filename: {filename}
file_size: {size_kb} KB
detected_at: {detected_at}
priority: {priority}
status: pending
---

## File Detected
New file dropped for processing.

## File Details
- Name: {filename}
- Size: {size_kb} KB
- Detected at: {detected_at}

## Suggested Actions
- [ ] Review the file content
- [ ] Decide what action to take
- [ ] Move to Done when complete

## Priority Reason
{priority_reason}
"""
    
    with open(action_path, 'w', encoding='utf-8') as f:
        f.write(content)
    
    return action_path


def append_to_log(filename, priority):
    """Append entry to daily log file."""
    today = datetime.now().strftime("%Y-%m-%d")
    log_filename = f"LOG_{today}.txt"
    log_path = os.path.join(LOGS_DIR, log_filename)
    
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_line = f"[{timestamp}] - Detected: {filename} - Priority: {priority}\n"
    
    with open(log_path, 'a', encoding='utf-8') as f:
        f.write(log_line)


def process_file(filepath):
    """Process a new file dropped in Inbox."""
    filename = os.path.basename(filepath)
    
    # Skip if already processed
    if filename in processed_files:
        return
    
    # Skip hidden files and directories
    if filename.startswith('.'):
        return
    
    try:
        # Get file size
        file_size = os.path.getsize(filepath)
        
        # Determine priority
        priority, keyword = get_priority(filename)
        
        # Create action item in Needs_Action
        create_action_item(filename, file_size, priority, keyword)
        
        # Append to log
        append_to_log(filename, priority)
        
        # Mark as processed
        processed_files.add(filename)
        
        # Print to console
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{timestamp}] NEW FILE: {filename} - Priority: {priority}")
        
    except Exception as e:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{timestamp}] ERROR processing {filename}: {e}")


class InboxHandler(FileSystemEventHandler):
    """Handle file system events in Inbox folder."""
    
    def on_created(self, event):
        if not event.is_directory:
            process_file(event.src_path)
    
    def on_modified(self, event):
        if not event.is_directory:
            process_file(event.src_path)


def main():
    """Main function to start watching Inbox folder."""
    # Ensure directories exist
    os.makedirs(INBOX_DIR, exist_ok=True)
    os.makedirs(NEEDS_ACTION_DIR, exist_ok=True)
    os.makedirs(LOGS_DIR, exist_ok=True)
    
    # Set up the observer
    event_handler = InboxHandler()
    observer = Observer()
    observer.schedule(event_handler, INBOX_DIR, recursive=False)
    
    # Start watching
    observer.start()
    
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] Watching Inbox...")
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
        print("\nFile watcher stopped.")
    
    observer.join()


if __name__ == "__main__":
    main()
