#!/usr/bin/env python3
"""
WhatsApp Watcher Script
Monitors WhatsApp Web for new messages using Playwright.
Creates action files for unread messages.
"""

import os
import re
import time
from datetime import datetime
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout

# Configuration paths
BASE_DIR = r"D:\Hackathon-Projects\Hackathon-0\AI_Employee_Vault\AI_Employee"
SESSION_DIR = os.path.join(BASE_DIR, "whatsapp_session")
NEEDS_ACTION_DIR = os.path.join(BASE_DIR, "Needs_Action")
LOGS_DIR = os.path.join(BASE_DIR, "Logs")
PROCESSED_WHATSAPP_PATH = os.path.join(BASE_DIR, "processed_whatsapp.txt")

# Check interval in seconds
CHECK_INTERVAL = 30

# High priority keywords (case-insensitive)
HIGH_PRIORITY_KEYWORDS = ["urgent", "invoice", "payment", "asap", "help", "order", "price", "quote"]

# WhatsApp Web URL
WHATSAPP_URL = "https://web.whatsapp.com"


def get_timestamp():
    """Return current timestamp in readable format."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_timestamp_for_filename():
    """Return timestamp suitable for filenames."""
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def get_today_date():
    """Return today's date for log filename."""
    return datetime.now().strftime("%Y-%m-%d")


def load_processed_chats():
    """Load set of processed message IDs.
    
    Format in file: ONE ID PER LINE
    Example:
        Seema_Urgent invoice payment needed please process
        Seema_order book karne hao3 hau
        Ahmad_hello how are you
    
    Returns: set of message IDs
    """
    processed = set()
    if os.path.exists(PROCESSED_WHATSAPP_PATH):
        try:
            with open(PROCESSED_WHATSAPP_PATH, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        processed.add(line)
        except Exception as e:
            print(f"[{get_timestamp()}] Error loading processed chats: {e}")
    return processed


def save_processed_chats(processed_ids):
    """Save all processed message IDs to file.
    
    Format: ONE ID PER LINE
    """
    try:
        with open(PROCESSED_WHATSAPP_PATH, "w", encoding="utf-8") as f:
            for msg_id in processed_ids:
                f.write(f"{msg_id}\n")
    except Exception as e:
        print(f"[{get_timestamp()}] Error saving processed chats: {e}")


def add_processed_message(processed_ids, msg_id):
    """Add a single message ID to processed set and save to file."""
    try:
        processed_ids.add(msg_id)
        save_processed_chats(processed_ids)
    except Exception as e:
        print(f"[{get_timestamp()}] Error adding processed message: {e}")


def is_first_run():
    """Check if this is the first run (no processed chats file)."""
    return not os.path.exists(PROCESSED_WHATSAPP_PATH) or os.path.getsize(PROCESSED_WHATSAPP_PATH) == 0


def create_message_id(sender, message_text):
    """Create unique message ID from sender and FULL message text.
    
    Format: sender_first_50_chars_of_message
    Example: Seema_Urgent invoice payment needed please pro
    
    Uses FULL message text (not truncated preview).
    """
    # Clean and truncate message text to 50 chars
    clean_text = message_text[:50].replace(' ', '_').replace('\n', '_').replace('\\', '')
    # Remove any problematic characters
    clean_text = re.sub(r'[^\w\s-]', '', clean_text).strip()
    return f"{sender}_{clean_text}"


def determine_priority(message_text):
    """Determine message priority based on keywords."""
    message_lower = message_text.lower() if message_text else ""
    for keyword in HIGH_PRIORITY_KEYWORDS:
        if keyword in message_lower:
            return "HIGH", keyword
    return "NORMAL", None


def create_whatsapp_file(sender_name, message_text, received_time, priority, priority_keyword):
    """Create .md file in Needs_Action folder."""
    # Sanitize sender name for filename
    safe_sender = re.sub(r'[^\w\s-]', '', sender_name).strip().replace(' ', '_')
    if not safe_sender:
        safe_sender = "Unknown"
    
    timestamp = get_timestamp_for_filename()
    filename = f"WHATSAPP_{safe_sender}_{timestamp}.md"
    filepath = os.path.join(NEEDS_ACTION_DIR, filename)
    
    # Generate priority reason
    if priority == "HIGH":
        priority_reason = f"Contains keyword: {priority_keyword}"
    else:
        priority_reason = "No urgent keywords found"
    
    content = f"""---
type: whatsapp
from: {sender_name}
message: {message_text}
received: {received_time}
priority: {priority}
status: pending
---

## WhatsApp Message
{message_text}

## Sender
{sender_name}

## Suggested Actions
- [ ] Reply to sender
- [ ] Forward if needed
- [ ] Archive after processing

## Priority Reason
[{priority_reason}]
"""
    
    try:
        os.makedirs(NEEDS_ACTION_DIR, exist_ok=True)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)
        return filename
    except Exception as e:
        print(f"[{get_timestamp()}] Error creating WhatsApp file: {e}")
        return None


def append_log(sender, priority):
    """Append log entry to daily log file."""
    today = get_today_date()
    log_filename = f"LOG_{today}.txt"
    log_filepath = os.path.join(LOGS_DIR, log_filename)
    
    timestamp = get_timestamp()
    log_entry = f"[{timestamp}] - WHATSAPP: {sender} - Priority: {priority}\n"
    
    try:
        os.makedirs(LOGS_DIR, exist_ok=True)
        with open(log_filepath, "a", encoding="utf-8") as f:
            f.write(log_entry)
    except Exception as e:
        print(f"[{get_timestamp()}] Error writing log: {e}")


def wait_for_whatsapp_load(page, timeout=120):
    """Wait for WhatsApp Web to load and user to be logged in."""
    print(f"[{get_timestamp()}] Waiting for WhatsApp Web to load...")

    # Chat list selectors to try (WhatsApp changes these frequently)
    chat_list_selectors = [
        '#pane-side',
        '[data-testid="chat-list"]',
        '[aria-label="Chat list"]',
        'div[role="grid"]',
        '._aigv',
        '._3YS_f',
        'div[role="navigation"]'
    ]

    try:
        # Wait for page to load
        page.wait_for_load_state("networkidle", timeout=30000)

        # Check if already logged in (look for chat list)
        for selector in chat_list_selectors:
            try:
                if page.query_selector(selector):
                    print(f"[{get_timestamp()}] Already logged in!")
                    print(f"[{get_timestamp()}] WhatsApp connected successfully!")
                    return True
            except Exception:
                pass

        # Not logged in - wait for QR code scan
        print(f"[{get_timestamp()}] QR code detected - Please scan within {timeout} seconds...")

        # Wait for QR code to appear first
        try:
            page.wait_for_selector('canvas[data-ref="wat"]', timeout=10000)
            print(f"[{get_timestamp()}] QR code displayed. Waiting for scan...")
        except PlaywrightTimeout:
            # QR might not show if already authenticated
            print(f"[{get_timestamp()}] QR code not found, may already be logged in")

        # Wait for login (check periodically)
        start_time = time.time()
        qr_scanned = False

        while time.time() - start_time < timeout:
            try:
                # Check if QR code is gone (means it was scanned)
                qr_element = page.query_selector('canvas[data-ref="wat"]')
                if qr_element is None and not qr_scanned:
                    print(f"[{get_timestamp()}] QR scanned! Waiting for chats to load...")
                    qr_scanned = True

                # Try each chat list selector
                for selector in chat_list_selectors:
                    try:
                        if page.query_selector(selector):
                            print(f"[{get_timestamp()}] WhatsApp connected successfully!")
                            return True
                    except Exception:
                        pass

                # Also check if URL contains web.whatsapp.com (indicates logged in)
                current_url = page.url
                if 'web.whatsapp.com' in current_url and qr_scanned:
                    print(f"[{get_timestamp()}] WhatsApp Web URL detected - assuming connected")

            except Exception:
                pass

            time.sleep(2)

        # If we get here, chat list was not detected
        print(f"[{get_timestamp()}] Chat list not detected but continuing...")
        
        # Check if we're at least on WhatsApp Web page
        if 'web.whatsapp.com' in page.url:
            print(f"[{get_timestamp()}] On WhatsApp Web page - will try to monitor anyway")
            return True
        
        return False

    except Exception as e:
        print(f"[{get_timestamp()}] Error waiting for WhatsApp load: {e}")
        return False


def is_group_chat(row):
    """Check if a chat row is a group chat (vs individual contact)."""
    try:
        # Group chats often have group icons or multiple participant indicators
        # Check for group-related elements
        if row.query_selector('[data-testid="icon-group"]'):
            return True
        if row.query_selector('[aria-label*="group"]'):
            return True
        if row.query_selector('[class*="group"]'):
            return True
        
        # Check sender name for common group indicators
        sender_elem = row.query_selector('span[dir="auto"]')
        if sender_elem:
            name = sender_elem.inner_text().lower()
            # Common group name patterns
            group_patterns = ['group', 'broadcast', 'community']
            for pattern in group_patterns:
                if pattern in name:
                    return True
        
        return False
    except Exception:
        return False  # Assume not group on error


def get_last_received_message(page):
    """Get the LAST RECEIVED message from an opened chat.
    
    This reads the actual message content, not the preview.
    Returns the FULL message text (not truncated).
    """
    # Message selectors - try in order to find last incoming message
    # These target messages received (not sent by me)
    message_selectors = [
        'div.message-in span.selectable-text span',
        'div[data-testid="msg-container"] span.selectable-text',
        '._ao3e.selectable-text span',
        'div[class*="focusable-list-item"]:last-child span[dir="ltr"]',
        'div[data-testid="message-in"] span.selectable-text',
        'div[class*="message-in"]:last-child span.selectable-text',
        'div[role="row"][aria-roledescription="Message"]:last-child span.selectable-text',
        'div[class*="copyable-text"]:last-child span[dir="auto"]',
    ]
    
    for selector in message_selectors:
        try:
            # Find ALL matching message elements
            message_elems = page.query_selector_all(selector)
            
            if message_elems:
                # Get the LAST one (most recent received message)
                last_elem = message_elems[-1]
                
                # Get innerText (NOT textContent which may include hidden chars)
                text = last_elem.inner_text()
                
                if text and len(text.strip()) > 0:
                    # Clean up the text
                    text = text.strip()
                    print(f"[{get_timestamp()}] Found message with selector: {selector[:40]}...")
                    return text
        except Exception:
            continue
    
    # Fallback: try to get any readable text from the chat
    try:
        # Try generic selectable text
        all_text_elems = page.query_selector_all('span.selectable-text')
        if all_text_elems:
            last_text = all_text_elems[-1].inner_text().strip()
            if last_text:
                print(f"[{get_timestamp()}] Fallback: got message from selectable-text")
                return last_text
    except Exception:
        pass
    
    return ""


def get_message_from_opened_chat(page):
    """Get the last message text from an opened chat.
    
    Waits for messages to load, then reads the last received message.
    Returns FULL message text (not truncated).
    """
    # Wait for messages to load
    time.sleep(2)
    
    # Try to wait for message container
    try:
        page.wait_for_selector('div[data-testid="msg-container"]', timeout=5000)
    except PlaywrightTimeout:
        print(f"[{get_timestamp()}] Message container not found, trying anyway...")
    
    # Get the last received message
    full_message = get_last_received_message(page)
    
    if full_message:
        print(f"[{get_timestamp()}] Full message text length: {len(full_message)} chars")
        return full_message
    
    return ""


def get_unread_chats(page):
    """Get list of unread chats from WhatsApp Web with unread counts."""
    unread_chats = []

    # Unread message selectors (WhatsApp changes these frequently)
    unread_selectors = [
        'span[data-testid="icon-unread-count"]',
        '._ahlk',
        'span[aria-label*="unread"]',
        '[data-testid="cell-frame-container"]',
        '[class*="unread"]',
    ]

    # Chat row selectors
    chat_row_selectors = [
        'div[role="row"]',
        'div[data-testid="chat-item"]',
        '._aigv div',
        '._3YS_f div',
        '#pane-side > div > div',
    ]

    try:
        # Try to wait for any chat list element
        try:
            page.wait_for_selector('#pane-side', timeout=10000)
        except PlaywrightTimeout:
            print(f"[{get_timestamp()}] Chat list not fully loaded, trying anyway...")

        # Find all chat rows using multiple selectors
        chat_rows = []
        for row_selector in chat_row_selectors:
            try:
                rows = page.query_selector_all(row_selector)
                if rows:
                    chat_rows.extend(rows)
                    break
            except Exception:
                continue

        if not chat_rows:
            print(f"[{get_timestamp()}] No chat rows found")
            return unread_chats

        print(f"[{get_timestamp()}] Found {len(chat_rows)} chat(s) to check")

        for row in chat_rows:
            try:
                is_unread = False
                unread_count = 1  # Default to 1 if unread but no number shown

                # Check for unread indicators with count
                for unread_selector in unread_selectors:
                    try:
                        elem = row.query_selector(unread_selector)
                        if elem:
                            is_unread = True
                            # Try to extract the number
                            try:
                                count_text = elem.inner_text()
                                if count_text and count_text.isdigit():
                                    unread_count = int(count_text)
                            except Exception:
                                pass
                            break
                    except Exception:
                        continue

                # Also check for green badge with numbers 1-9
                if not is_unread:
                    for i in range(1, 10):
                        try:
                            if row.query_selector(f'span:has-text("{i}")'):
                                is_unread = True
                                unread_count = i
                                break
                        except Exception:
                            continue

                if is_unread:
                    # Skip group chats - only process individual chats
                    if is_group_chat(row):
                        print(f"[{get_timestamp()}] Skipping group chat")
                        continue

                    # Extract sender name
                    sender_name = "Unknown"
                    try:
                        sender_elem = row.query_selector('span[dir="auto"]')
                        if sender_elem:
                            sender_name = sender_elem.inner_text()
                    except Exception:
                        pass

                    # Extract last message preview from chat list
                    message_preview = ""
                    try:
                        message_elem = row.query_selector('span[dir="auto"]:last-child')
                        if message_elem:
                            message_preview = message_elem.inner_text()
                    except Exception:
                        pass

                    # Extract time
                    time_text = get_timestamp()
                    try:
                        time_elem = row.query_selector('span[dir="auto"][class*="time"]')
                        if time_elem:
                            time_text = time_elem.inner_text()
                    except Exception:
                        pass

                    if sender_name and sender_name != "Unknown":
                        unread_chats.append({
                            "sender": sender_name,
                            "message_preview": message_preview if message_preview else "No message preview",
                            "time": time_text,
                            "unread_count": unread_count,
                            "row": row  # Keep reference for clicking
                        })
            except Exception:
                continue

    except Exception as e:
        print(f"[{get_timestamp()}] Error getting unread chats: {e}")

    return unread_chats


def check_messages(page, processed_ids, is_first_run_flag):
    """Check for new unread messages and process them.

    On FIRST RUN:
    - Save all current unread chat message IDs to processed set
    - Do NOT create any .md files
    - Just mark them as "already seen"

    On SUBSEQUENT RUNS:
    - Click on each unread chat to read FULL message
    - Create unique message ID: sender_FULL_message_text[:50]
    - If ID in processed set = same message, SKIP
    - If ID NOT in processed set = new message, PROCESS and save ID
    """
    new_count = 0
    max_new_per_cycle = 10  # Limit to 10 new messages per cycle

    try:
        print(f"[{get_timestamp()}] Checking messages...")

        # Refresh the page to get latest messages
        try:
            page.reload(wait_until="networkidle", timeout=30000)
            time.sleep(3)  # Wait for messages to load
        except Exception as e:
            print(f"[{get_timestamp()}] Error refreshing page: {e}")
            return new_count, processed_ids, False

        # Get unread chats
        unread_chats = get_unread_chats(page)

        if not unread_chats:
            print(f"[{get_timestamp()}] No unread messages.")
            return new_count, processed_ids, False

        print(f"[{get_timestamp()}] Found {len(unread_chats)} unread chat(s).")

        # FIRST RUN: Just save all existing message IDs, don't process
        if is_first_run_flag:
            print(f"[{get_timestamp()}] First run - saving existing chats, monitoring for NEW messages...")
            for chat in unread_chats:
                sender = chat.get("sender", "Unknown")
                message_preview = chat.get("message_preview", "")
                
                # Create message ID from preview (will be updated with full message later)
                msg_id = create_message_id(sender, message_preview)
                processed_ids.add(msg_id)
            
            # Save all to file
            save_processed_chats(processed_ids)
            print(f"[{get_timestamp()}] Saved {len(processed_ids)} message IDs. Will only process NEW incoming messages.")
            return 0, processed_ids, True

        # SUBSEQUENT RUNS: Process only NEW messages
        for chat in unread_chats:
            # Limit new messages per cycle
            if new_count >= max_new_per_cycle:
                print(f"[{get_timestamp()}] Reached max {max_new_per_cycle} new messages for this cycle")
                break

            sender = chat.get("sender", "Unknown")
            time_received = chat.get("time", get_timestamp())

            # Click on chat to read FULL message content
            full_message = ""
            try:
                # Click on the chat row to open it
                row = chat.get("row")
                if row:
                    row.click(timeout=5000)
                    print(f"[{get_timestamp()}] Opened chat with: {sender}")

                    # Wait for messages to load and read FULL message
                    full_message = get_message_from_opened_chat(page)

                    # Go back to chat list
                    page.keyboard.press('Escape')
                    time.sleep(1)  # Wait for navigation back

            except Exception as e:
                print(f"[{get_timestamp()}] Error reading message from chat: {e}")
                # Fallback to preview
                full_message = chat.get("message_preview", "")

            if not full_message:
                print(f"[{get_timestamp()}] No message content found for {sender}, skipping")
                continue

            # Print FULL message text in console
            print(f"[{get_timestamp()}] Full message from {sender}: {full_message[:80]}...")

            # Create unique message ID using FULL message text
            current_msg_id = create_message_id(sender, full_message)

            # KEY CHECK: If ID already in processed set = SKIP
            if current_msg_id in processed_ids:
                print(f"[{get_timestamp()}] Already processed: {sender}")
                print(f"[{get_timestamp()}]   Message ID: {current_msg_id[:60]}...")
                continue

            # NEW message! Process it
            print(f"[{get_timestamp()}] New message detected from {sender}")

            # Determine priority from FULL message content
            priority, keyword = determine_priority(full_message)

            # Create WhatsApp file
            filename = create_whatsapp_file(sender, full_message, time_received, priority, keyword)

            if filename:
                # Save message ID to processed set
                add_processed_message(processed_ids, current_msg_id)

                # Append to log
                append_log(sender, priority)

                # Console output
                print(f"[{get_timestamp()}] NEW MESSAGE: {sender} - Priority: {priority}")
                print(f"[{get_timestamp()}]   Message ID saved: {current_msg_id[:60]}...")
                new_count += 1

        return new_count, processed_ids, False

    except Exception as e:
        print(f"[{get_timestamp()}] Error checking messages: {e}")
        return new_count, processed_ids, False


def main():
    """Main function - start WhatsApp Web monitoring."""
    print(f"[{get_timestamp()}] WhatsApp Watcher started...")

    # Ensure directories exist
    os.makedirs(SESSION_DIR, exist_ok=True)
    os.makedirs(NEEDS_ACTION_DIR, exist_ok=True)
    os.makedirs(LOGS_DIR, exist_ok=True)

    # Load processed message IDs (set)
    processed_ids = load_processed_chats()

    # Check if this is first run
    first_run = is_first_run()

    if first_run:
        print(f"[{get_timestamp()}] No existing processed messages found - this is FIRST RUN")
    else:
        print(f"[{get_timestamp()}] Loaded {len(processed_ids)} previously processed message IDs.")

    with sync_playwright() as p:
        # Launch Chromium browser (non-headless so user can see and scan QR)
        try:
            browser = p.chromium.launch_persistent_context(
                user_data_dir=SESSION_DIR,
                headless=False,  # Show browser for QR scan
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-dev-shm-usage"
                ]
            )
        except Exception as e:
            print(f"[{get_timestamp()}] Error launching browser: {e}")
            return

        # Create new page or use existing
        if len(browser.pages) > 0:
            page = browser.pages[0]
        else:
            page = browser.new_page()

        # Navigate to WhatsApp Web
        try:
            page.goto(WHATSAPP_URL, wait_until="networkidle", timeout=60000)
        except Exception as e:
            print(f"[{get_timestamp()}] Error navigating to WhatsApp: {e}")
            browser.close()
            return

        # Wait for login
        if not wait_for_whatsapp_load(page, timeout=120):
            print(f"[{get_timestamp()}] Failed to connect to WhatsApp Web. Exiting.")
            browser.close()
            return

        print(f"[{get_timestamp()}] Starting message monitoring (checking every {CHECK_INTERVAL}s)...")

        # Infinite loop
        while True:
            try:
                # Check for new messages
                new_count, processed_ids, first_run_completed = check_messages(
                    page,
                    processed_ids,
                    first_run
                )

                # Update first_run flag after first check
                if first_run_completed:
                    first_run = False

                if new_count > 0:
                    print(f"[{get_timestamp()}] Processed {new_count} new message(s).")

                # Sleep before next check
                time.sleep(CHECK_INTERVAL)

            except KeyboardInterrupt:
                print(f"\n[{get_timestamp()}] WhatsApp Watcher stopped by user.")
                break
            except Exception as e:
                print(f"[{get_timestamp()}] Unexpected error in main loop: {e}")
                # Continue loop - never crash
                time.sleep(CHECK_INTERVAL)

        # Close browser (only reached on keyboard interrupt)
        browser.close()


if __name__ == "__main__":
    main()
