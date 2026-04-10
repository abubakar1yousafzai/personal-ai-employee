#!/usr/bin/env python3
"""
Gmail Watcher Script
Monitors Gmail for unread + important emails and creates action files.
"""

import os
import time
import base64
from datetime import datetime
from email.parser import Parser
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# Configuration paths
BASE_DIR = r"D:\Hackathon-Projects\Hackathon-0\AI_Employee_Vault\AI_Employee"
CREDENTIALS_PATH = os.path.join(BASE_DIR, "credentials.json")
TOKEN_PATH = os.path.join(BASE_DIR, "token.json")
NEEDS_ACTION_DIR = os.path.join(BASE_DIR, "Needs_Action")
PROCESSED_EMAILS_PATH = os.path.join(BASE_DIR, "processed_emails.txt")
LOGS_DIR = os.path.join(BASE_DIR, "Logs")

# Gmail API scopes
SCOPES = [
  "https://www.googleapis.com/auth/gmail.readonly",
  "https://www.googleapis.com/auth/gmail.send",
  "https://www.googleapis.com/auth/gmail.modify"
]

# High priority keywords (case-insensitive)
HIGH_PRIORITY_KEYWORDS = ["urgent", "invoice", "payment", "asap", "help"]

# Check interval in seconds
CHECK_INTERVAL = 120


def get_timestamp():
    """Return current timestamp in readable format."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_today_date():
    """Return today's date for log filename."""
    return datetime.now().strftime("%Y-%m-%d")


def load_processed_emails():
    """Load set of already processed email IDs."""
    processed = set()
    if os.path.exists(PROCESSED_EMAILS_PATH):
        try:
            with open(PROCESSED_EMAILS_PATH, "r", encoding="utf-8") as f:
                for line in f:
                    email_id = line.strip()
                    if email_id:
                        processed.add(email_id)
        except Exception:
            pass
    return processed


def save_processed_email(email_id):
    """Append email ID to processed emails file."""
    try:
        with open(PROCESSED_EMAILS_PATH, "a", encoding="utf-8") as f:
            f.write(email_id + "\n")
    except Exception as e:
        print(f"[{get_timestamp()}] Error saving processed email: {e}")


def determine_priority(subject):
    """Determine email priority based on subject keywords."""
    subject_lower = subject.lower() if subject else ""
    for keyword in HIGH_PRIORITY_KEYWORDS:
        if keyword in subject_lower:
            return "HIGH"
    return "NORMAL"


def decode_base64_url(data):
    """Decode base64url encoded data."""
    if not data:
        return ""
    # Add padding if needed
    padding = 4 - len(data) % 4
    if padding != 4:
        data += "=" * padding
    # Replace URL-safe characters
    data = data.replace("-", "+").replace("_", "/")
    try:
        return base64.b64decode(data).decode("utf-8", errors="replace")
    except Exception:
        return ""


def extract_email_content(message):
    """Extract sender, subject, snippet, and body from Gmail message."""
    headers = message.get("payload", {}).get("headers", [])
    
    sender = ""
    subject = ""
    
    for header in headers:
        name = header.get("name", "").lower()
        value = header.get("value", "")
        if name == "from":
            sender = value
        elif name == "subject":
            subject = value
    
    # Get snippet
    snippet = message.get("snippet", "")
    snippet = decode_base64_url(snippet) if snippet else ""
    
    # Try to get full body
    body = ""
    payload = message.get("payload", {})
    parts = payload.get("parts", [])
    
    if parts:
        # Multipart message - look for text/plain or text/html
        for part in parts:
            mime_type = part.get("mimeType", "")
            if mime_type == "text/plain":
                body_data = part.get("body", {}).get("data", "")
                body = decode_base64_url(body_data)
                break
            elif mime_type == "text/html" and not body:
                body_data = part.get("body", {}).get("data", "")
                body = decode_base64_url(body_data)
    else:
        # Single part message
        body_data = payload.get("body", {}).get("data", "")
        body = decode_base64_url(body_data)
    
    # Use snippet if body is empty
    if not body:
        body = snippet
    
    return sender, subject, snippet, body


def create_email_file(sender, subject, received, priority, message_id, snippet):
    """Create .md file in Needs_Action folder."""
    # Sanitize message_id for filename
    safe_message_id = message_id.replace("/", "_").replace(":", "_")
    filename = f"EMAIL_{safe_message_id}.md"
    filepath = os.path.join(NEEDS_ACTION_DIR, filename)
    
    content = f"""---
type: email
from: {sender}
subject: {subject}
received: {received}
priority: {priority}
status: pending
---

## Email Content
{snippet}

## Suggested Actions
- [ ] Reply to sender
- [ ] Forward if needed
- [ ] Archive after processing
"""
    
    try:
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)
        return True
    except Exception as e:
        print(f"[{get_timestamp()}] Error creating email file: {e}")
        return False


def append_log(subject, sender, priority):
    """Append log entry to daily log file."""
    today = get_today_date()
    log_filename = f"LOG_{today}.txt"
    log_filepath = os.path.join(LOGS_DIR, log_filename)
    
    timestamp = get_timestamp()
    log_entry = f"[{timestamp}] - EMAIL: {subject} - From: {sender} - Priority: {priority}\n"
    
    try:
        # Ensure Logs directory exists
        os.makedirs(LOGS_DIR, exist_ok=True)
        with open(log_filepath, "a", encoding="utf-8") as f:
            f.write(log_entry)
    except Exception as e:
        print(f"[{get_timestamp()}] Error writing log: {e}")


def authenticate_gmail():
    """Authenticate with Gmail API and return service object."""
    creds = None
    
    # Load existing token if available
    if os.path.exists(TOKEN_PATH):
        try:
            creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)
        except Exception as e:
            print(f"[{get_timestamp()}] Error loading token: {e}")
            creds = None
    
    # If credentials are invalid/expired, refresh or re-authenticate
    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
        except Exception as e:
            print(f"[{get_timestamp()}] Token refresh failed: {e}")
            creds = None
    
    # If no valid credentials, start OAuth flow
    if not creds or not creds.valid:
        try:
            if os.path.exists(CREDENTIALS_PATH):
                print(f"[{get_timestamp()}] Starting OAuth authentication...")
                flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_PATH, SCOPES)
                creds = flow.run_local_server(port=0)
                
                # Save credentials
                with open(TOKEN_PATH, "w", encoding="utf-8") as f:
                    f.write(creds.to_json())
                print(f"[{get_timestamp()}] Token saved successfully.")
            else:
                print(f"[{get_timestamp()}] ERROR: credentials.json not found at {CREDENTIALS_PATH}")
                return None
        except Exception as e:
            print(f"[{get_timestamp()}] Authentication error: {e}")
            return None
    
    # Build Gmail API service
    try:
        service = build("gmail", "v1", credentials=creds)
        return service
    except Exception as e:
        print(f"[{get_timestamp()}] Error building Gmail service: {e}")
        return None


def check_gmail(service, processed_emails):
    """Check Gmail for unread emails from the last 24 hours."""
    new_emails_count = 0

    try:
        # Query for unread emails received in the last 24 hours
        # is:unread newer_than:1d
        query = "is:unread newer_than:1d"
        
        results = service.users().messages().list(
            userId="me",
            q=query,
            maxResults=50
        ).execute()
        
        messages = results.get("messages", [])
        
        if not messages:
            print(f"[{get_timestamp()}] No new unread + important emails.")
            return new_emails_count, processed_emails
        
        print(f"[{get_timestamp()}] Found {len(messages)} unread + important email(s).")
        
        for message in messages:
            message_id = message["id"]
            
            # Skip if already processed
            if message_id in processed_emails:
                continue
            
            # Get full message details
            try:
                msg = service.users().messages().get(
                    userId="me",
                    id=message_id,
                    format="full"
                ).execute()
            except HttpError as e:
                print(f"[{get_timestamp()}] Error fetching message {message_id}: {e}")
                continue
            
            # Extract email content
            sender, subject, snippet, body = extract_email_content(msg)
            
            # Get received date
            headers = msg.get("payload", {}).get("headers", [])
            received = ""
            for header in headers:
                if header.get("name", "").lower() == "date":
                    received = header.get("value", "")
                    break
            
            if not received:
                received = get_timestamp()
            
            # Determine priority
            priority = determine_priority(subject)
            
            # Create email file
            if create_email_file(sender, subject, received, priority, message_id, snippet or body):
                # Save as processed
                save_processed_email(message_id)
                processed_emails.add(message_id)
                
                # Append to log
                append_log(subject, sender, priority)
                
                # Console output
                print(f"[{get_timestamp()}] NEW EMAIL: {subject} - Priority: {priority}")
                new_emails_count += 1
            else:
                print(f"[{get_timestamp()}] Failed to create file for email: {subject}")
        
        return new_emails_count, processed_emails
        
    except HttpError as e:
        print(f"[{get_timestamp()}] Gmail API error: {e}")
        return new_emails_count, processed_emails
    except Exception as e:
        print(f"[{get_timestamp()}] Unexpected error checking Gmail: {e}")
        return new_emails_count, processed_emails


def main():
    """Main function - infinite loop checking Gmail."""
    print(f"[{get_timestamp()}] Gmail Watcher started...")
    
    # Ensure Needs_Action directory exists
    os.makedirs(NEEDS_ACTION_DIR, exist_ok=True)
    
    # Load previously processed emails
    processed_emails = load_processed_emails()
    print(f"[{get_timestamp()}] Loaded {len(processed_emails)} previously processed email IDs.")
    
    # Authenticate with Gmail
    service = authenticate_gmail()
    if not service:
        print(f"[{get_timestamp()}] Failed to authenticate. Exiting.")
        return
    
    print(f"[{get_timestamp()}] Gmail authentication successful. Monitoring every {CHECK_INTERVAL} seconds...")
    
    # Infinite loop
    while True:
        try:
            print(f"[{get_timestamp()}] Checking Gmail...")
            
            # Check for new emails
            new_count, processed_emails = check_gmail(service, processed_emails)
            
            if new_count > 0:
                print(f"[{get_timestamp()}] Processed {new_count} new email(s).")
            
            # Sleep before next check
            time.sleep(CHECK_INTERVAL)
            
        except KeyboardInterrupt:
            print(f"\n[{get_timestamp()}] Gmail Watcher stopped by user.")
            break
        except Exception as e:
            print(f"[{get_timestamp()}] Unexpected error in main loop: {e}")
            # Continue loop - never crash
            time.sleep(CHECK_INTERVAL)


if __name__ == "__main__":
    main()
