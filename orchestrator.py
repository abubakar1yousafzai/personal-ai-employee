#!/usr/bin/env python3
"""
Orchestrator Script
Monitors Needs_Action, Approved, and Rejected folders.
Processes new files and handles approvals/rejections.
"""

import os
import time
import shutil
import subprocess
import json
import re
import base64
from datetime import datetime
from email.mime.text import MIMEText
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

# Configuration paths
BASE_DIR = r"D:\Hackathon-Projects\Hackathon-0\AI_Employee_Vault\AI_Employee"
CREDENTIALS_PATH = os.path.join(BASE_DIR, "credentials.json")
TOKEN_PATH = os.path.join(BASE_DIR, "token.json")
NEEDS_ACTION_DIR = os.path.join(BASE_DIR, "Needs_Action")
PLANS_DIR = os.path.join(BASE_DIR, "Plans")
PENDING_APPROVAL_DIR = os.path.join(BASE_DIR, "Pending_Approval")
APPROVED_DIR = os.path.join(BASE_DIR, "Approved")
REJECTED_DIR = os.path.join(BASE_DIR, "Rejected")
DONE_DIR = os.path.join(BASE_DIR, "Done")
LOGS_DIR = os.path.join(BASE_DIR, "Logs")
DASHBOARD_PATH = os.path.join(BASE_DIR, "Dashboard.md")
PROCESSED_ITEMS_PATH = os.path.join(BASE_DIR, "processed_items.txt")

# Watch interval
WATCH_INTERVAL = 1

# Auto-reply message for approved emails
AUTO_REPLY_MESSAGE = """Thank you for your email. We have received your message and will process it shortly.

Best regards,
AI Employee"""


def get_timestamp():
    """Return current timestamp in readable format."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_today_date():
    """Return today's date for log filename."""
    return datetime.now().strftime("%Y-%m-%d")


def get_timestamp_for_filename():
    """Return timestamp suitable for filenames."""
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def load_processed_items():
    """Load set of already processed items."""
    processed = set()
    if os.path.exists(PROCESSED_ITEMS_PATH):
        try:
            with open(PROCESSED_ITEMS_PATH, "r", encoding="utf-8") as f:
                for line in f:
                    item = line.strip()
                    if item:
                        processed.add(item)
        except Exception:
            pass
    return processed


def save_processed_item(filename):
    """Append filename to processed items file."""
    try:
        with open(PROCESSED_ITEMS_PATH, "a", encoding="utf-8") as f:
            f.write(filename + "\n")
    except Exception as e:
        print(f"[{get_timestamp()}] Error saving processed item: {e}")


def detect_file_type(content):
    """Detect file type from content (email or file_drop)."""
    content_lower = content.lower()

    # Check for type field in frontmatter
    if "type: email" in content_lower:
        return "email"
    elif "type: file_drop" in content_lower:
        return "file_drop"

    # Fallback detection based on content patterns
    if "from:" in content_lower and "subject:" in content_lower:
        return "email"
    elif "filename:" in content_lower or "file detected" in content_lower:
        return "file_drop"

    return "unknown"


def detect_priority(content):
    """Detect priority from content (HIGH or NORMAL)."""
    content_lower = content.lower()

    # Check for priority field in frontmatter
    if "priority: high" in content_lower:
        return "HIGH"
    elif "priority: normal" in content_lower:
        return "NORMAL"

    # Fallback: check for urgent keywords
    urgent_keywords = ["urgent", "asap", "high priority", "immediate"]
    for keyword in urgent_keywords:
        if keyword in content_lower:
            return "HIGH"

    return "NORMAL"


def extract_email_details(content):
    """Extract email details from content."""
    details = {}
    lines = content.split("\n")

    for line in lines:
        line = line.strip()
        if line.lower().startswith("from:"):
            details["from"] = line[5:].strip()
        elif line.lower().startswith("subject:"):
            details["subject"] = line[8:].strip()
        elif line.lower().startswith("received:"):
            details["received"] = line[9:].strip()

    return details


def extract_file_details(content):
    """Extract file details from content."""
    details = {}
    lines = content.split("\n")

    for line in lines:
        line = line.strip()
        if line.lower().startswith("filename:"):
            details["filename"] = line[9:].strip()
        elif line.lower().startswith("size:"):
            details["size"] = line[5:].strip()
        elif line.lower().startswith("detected_at:"):
            details["detected_at"] = line[12:].strip()

    return details


def extract_approval_details(content):
    """Extract approval file details including source_file reference."""
    details = {}
    lines = content.split("\n")

    for line in lines:
        line = line.strip()
        if line.lower().startswith("source_file:"):
            details["source_file"] = line[12:].strip()
        elif line.lower().startswith("type:"):
            details["type"] = line[5:].strip()
        elif line.lower().startswith("from:"):
            details["from"] = line[5:].strip()
        elif line.lower().startswith("subject:"):
            details["subject"] = line[8:].strip()

    return details


def analyze_email_intent(content):
    """Analyze email content to determine sender intent and recommended action."""
    content_lower = content.lower()
    lines = content.split("\n")

    # Extract key fields
    details = extract_email_details(content)
    sender = details.get("from", "Unknown")
    subject = details.get("subject", "Unknown")

    # Get the body (everything after headers)
    body_start = 0
    for i, line in enumerate(lines):
        if line.strip() == "" and i > 2:
            body_start = i + 1
            break
    body = "\n".join(lines[body_start:]).strip().lower()

    # Intent detection based on keywords and patterns
    intents = []
    actions = []
    sensitivity = "LOW"
    requires_approval = "NO"
    approval_reason = ""

    # Meeting/Calendar requests
    if any(kw in body for kw in ["meeting", "schedule", "calendar", "appointment", "available"]):
        intents.append("The sender is requesting a meeting or scheduling appointment")
        actions.append("Check calendar availability and propose suitable time slots")
        sensitivity = "LOW"

    # Information requests
    elif any(kw in body for kw in ["could you", "please send", "i need", "can you provide", "information about", "details"]):
        intents.append("The sender is requesting information or documents")
        actions.append("Gather the requested information and prepare a response with relevant details")
        sensitivity = "MEDIUM"
        requires_approval = "YES"
        approval_reason = "Information sharing should be verified for accuracy before sending"

    # Complaints or issues
    elif any(kw in body for kw in ["complaint", "issue", "problem", "not working", "dissatisfied", "concern", "wrong", "error"]):
        intents.append("The sender is reporting a problem or expressing dissatisfaction")
        actions.append("Acknowledge the issue, investigate root cause, and propose a resolution timeline")
        sensitivity = "HIGH"
        requires_approval = "YES"
        approval_reason = "Customer-facing issue resolution requires human oversight"

    # Financial/payment matters
    elif any(kw in body for kw in ["payment", "invoice", "billing", "refund", "price", "cost", "budget", "financial"]):
        intents.append("The sender is inquiring about financial matters")
        actions.append("Review financial records and prepare a detailed response with relevant figures")
        sensitivity = "HIGH"
        requires_approval = "YES"
        approval_reason = "Financial communications require verification before sending"

    # Partnership or collaboration
    elif any(kw in body for kw in ["partner", "collaborate", "collaboration", "work together", "proposal", "opportunity"]):
        intents.append("The sender is proposing a partnership or collaboration")
        actions.append("Evaluate the proposal and draft a professional response expressing interest or declining politely")
        sensitivity = "MEDIUM"
        requires_approval = "YES"
        approval_reason = "Partnership decisions require strategic input"

    # Follow-up or reminder
    elif any(kw in body for kw in ["follow up", "following up", "reminder", "still waiting", "any update", "checking in"]):
        intents.append("The sender is following up on a previous request")
        actions.append("Check status of the original request and provide a progress update")
        sensitivity = "LOW"

    # Thank you or acknowledgment
    elif any(kw in body for kw in ["thank you", "thanks", "appreciate", "grateful"]):
        intents.append("The sender is expressing gratitude or acknowledging receipt")
        actions.append("Send a brief acknowledgment confirming continued support")
        sensitivity = "LOW"

    # Default: general inquiry
    else:
        intents.append("The sender has sent a general inquiry or message")
        actions.append("Review the message content carefully and draft an appropriate response")
        sensitivity = "LOW"

    # Check for sensitive content markers
    sensitive_markers = ["confidential", "private", "sensitive", "urgent", "asap", "immediately"]
    if any(kw in content_lower for kw in sensitive_markers):
        sensitivity = "HIGH"
        if requires_approval == "NO":
            requires_approval = "YES"
            approval_reason = "Message contains sensitive or urgent content requiring review"

    # Build next steps
    next_steps = []
    next_steps.append(f"Review full email from {sender}")
    for action in actions:
        next_steps.append(action)
    if requires_approval == "YES":
        next_steps.append("Submit draft response for approval before sending")
    else:
        next_steps.append("Draft and send response")
    next_steps.append("Log action and move to Done")

    # Draft response
    draft = generate_email_draft(sender, subject, intents[0] if intents else "general inquiry", actions[0] if actions else "review and respond")

    return {
        "intent": intents[0] if intents else "Unknown intent",
        "recommended_action": actions[0] if actions else "Review and respond appropriately",
        "sensitivity": sensitivity,
        "requires_approval": requires_approval,
        "approval_reason": approval_reason,
        "next_steps": next_steps,
        "draft_response": draft,
    }


def generate_email_draft(sender, subject, intent, action):
    """Generate a professional email draft response."""
    sender_name = sender.split("<")[0].strip() if "<" in sender else sender

    draft = f"""Dear {sender_name},

Thank you for your email regarding: {subject}

We appreciate you reaching out to us. {intent}

We are currently reviewing your message and will take the following steps: {action}

You can expect a detailed response from us shortly. Should you have any immediate questions, please do not hesitate to contact us.

Best regards,
AI Employee
Employee Vault"""
    return draft


def analyze_whatsapp_intent(content):
    """Analyze WhatsApp message content to determine intent and action."""
    content_lower = content.lower()
    lines = content.split("\n")

    # Extract sender name from content
    sender = "Unknown"
    for line in lines:
        if line.strip().startswith("From:"):
            sender = line.split(":", 1)[1].strip()
            break

    # Get message body
    body = ""
    for i, line in enumerate(lines):
        if line.strip().startswith("Message:"):
            body = line.split(":", 1)[1].strip().lower()
            break

    intents = []
    actions = []
    sensitivity = "LOW"
    requires_approval = "NO"
    approval_reason = ""

    # Quick/informal message
    if len(body.split()) < 10:
        intents.append("The sender sent a brief informal message")
        actions.append("Acknowledge the message and respond appropriately")
        sensitivity = "LOW"
    # Question
    elif "?" in body:
        intents.append("The sender is asking a question via WhatsApp")
        actions.append("Research the answer and provide a helpful response")
        sensitivity = "MEDIUM"
    # Task or request
    elif any(kw in body for kw in ["can you", "please", "need", "send me", "check", "look into"]):
        intents.append("The sender is making a specific request via WhatsApp")
        actions.append("Process the request and provide a status update")
        sensitivity = "MEDIUM"
        requires_approval = "YES"
        approval_reason = "WhatsApp requests should be verified before actioning"
    # Default
    else:
        intents.append("The sender sent a general WhatsApp message")
        actions.append("Review the message and respond appropriately")
        sensitivity = "LOW"

    next_steps = []
    next_steps.append(f"Review WhatsApp message from {sender}")
    for action in actions:
        next_steps.append(action)
    next_steps.append("Log action and move to Done")

    return {
        "intent": intents[0] if intents else "Unknown intent",
        "recommended_action": actions[0] if actions else "Review and respond",
        "sensitivity": sensitivity,
        "requires_approval": requires_approval,
        "approval_reason": approval_reason,
        "next_steps": next_steps,
    }


def create_plan_file(original_filename, file_type, priority, content):
    """Create an INTELLIGENT Plan.md file in Plans folder using content analysis."""
    timestamp = get_timestamp_for_filename()
    base_name = original_filename.replace(".md", "")
    plan_filename = f"PLAN_{base_name}_{timestamp}.md"
    plan_filepath = os.path.join(PLANS_DIR, plan_filename)

    # Perform intelligent analysis based on file type
    if file_type == "email":
        analysis = analyze_email_intent(content)
        details = extract_email_details(content)
        sender = details.get("from", "Unknown")
        subject = details.get("subject", "Unknown")

        situation_summary = f"An email was received from {sender} with the subject '{subject}'. {analysis['intent']}."

        sender_intent = analysis["intent"]
        recommended_action = analysis["recommended_action"]
        draft_response = analysis["draft_response"]
        sensitivity = analysis["sensitivity"]
        requires_approval = analysis["requires_approval"]
        approval_reason = analysis["approval_reason"]
        next_steps = analysis["next_steps"]

    elif file_type == "whatsapp":
        analysis = analyze_whatsapp_intent(content)
        lines = content.split("\n")
        sender = "Unknown"
        message = ""
        for line in lines:
            if line.strip().startswith("From:"):
                sender = line.split(":", 1)[1].strip()
            if line.strip().startswith("Message:"):
                message = line.split(":", 1)[1].strip()

        situation_summary = f"A WhatsApp message was received from {sender}. {analysis['intent']}."

        sender_intent = analysis["intent"]
        recommended_action = analysis["recommended_action"]
        draft_response = ""
        sensitivity = analysis["sensitivity"]
        requires_approval = analysis["requires_approval"]
        approval_reason = analysis["approval_reason"]
        next_steps = analysis["next_steps"]

    else:
        # Generic file_drop or unknown
        situation_summary = f"A file ({original_filename}) was dropped into the Needs_Action folder. Manual review is required to determine the content and required actions."
        sender_intent = "Unknown - file requires manual review"
        recommended_action = "Open and review the file content to determine next steps"
        draft_response = ""
        sensitivity = "MEDIUM"
        requires_approval = "YES"
        approval_reason = "Unknown file type requires human assessment"
        next_steps = [
            "Open and read the file content",
            "Determine the type of content and required action",
            "Update this plan with specific steps",
            "Process accordingly and move to Done",
        ]

    # Override sensitivity if priority is HIGH
    if priority == "HIGH" and sensitivity != "HIGH":
        sensitivity = "MEDIUM"
        if requires_approval == "NO":
            requires_approval = "YES"
            approval_reason = "Item flagged as HIGH priority requires review"

    # Build next steps checklist
    next_steps_md = "\n".join([f"- [ ] {step}" for step in next_steps])

    # Build draft response section
    draft_section = ""
    if draft_response:
        draft_section = f"""## Draft Response
```
{draft_response}
```
"""
    else:
        draft_section = "## Draft Response\nNo draft response required for this item type.\n"

    # Build the full plan content
    plan_content = f"""---
created: {get_timestamp()}
source_file: {original_filename}
type: {file_type}
priority: {priority}
status: in_progress
ai_analyzed: true
---

## Situation Summary
{situation_summary}

## Sender Intent
{sender_intent}

## Recommended Action
{recommended_action}

{draft_section}
## Risk Assessment
- Sensitivity: {sensitivity}
- Requires Approval: {requires_approval}
- Reason: {approval_reason if approval_reason else "Standard item, no special risk identified"}

## Next Steps
{next_steps_md}
"""

    try:
        os.makedirs(PLANS_DIR, exist_ok=True)
        with open(plan_filepath, "w", encoding="utf-8") as f:
            f.write(plan_content)

        # Print intelligent summary
        print(f"[{get_timestamp()}] PLAN GENERATED: Intelligent plan created for {original_filename}")
        print(f"[{get_timestamp()}] Sender wants: {sender_intent}")
        print(f"[{get_timestamp()}] Recommended: {recommended_action}")

        return plan_filename
    except Exception as e:
        print(f"[{get_timestamp()}] Error creating plan file: {e}")
        return None


def create_approval_file(original_filename, file_type, priority, content):
    """Create approval file in Pending_Approval folder for HIGH priority items."""
    timestamp = get_timestamp_for_filename()
    base_name = original_filename.replace(".md", "")
    approval_filename = f"APPROVAL_{base_name}_{timestamp}.md"
    approval_filepath = os.path.join(PENDING_APPROVAL_DIR, approval_filename)

    approval_content = f"""---
type: approval_request
source_file: {original_filename}
priority: HIGH
created: {get_timestamp()}
status: pending
---

## Approval Required
HIGH priority item detected. Please review.

## Details
{content}

## To Approve
Move this file to Approved folder.

## To Reject
Move this file to Rejected folder.
"""

    try:
        os.makedirs(PENDING_APPROVAL_DIR, exist_ok=True)
        with open(approval_filepath, "w", encoding="utf-8") as f:
            f.write(approval_content)
        return approval_filename
    except Exception as e:
        print(f"[{get_timestamp()}] Error creating approval file: {e}")
        return None


def find_related_plan(source_filename):
    """Find related PLAN file in Plans folder based on source filename."""
    if not os.path.exists(PLANS_DIR):
        return None

    base_name = source_filename.replace(".md", "")
    for filename in os.listdir(PLANS_DIR):
        if filename.startswith("PLAN_") and base_name in filename:
            return os.path.join(PLANS_DIR, filename)
    return None


def find_related_email_file(source_filename):
    """Find related EMAIL file in Needs_Action folder."""
    if not os.path.exists(NEEDS_ACTION_DIR):
        return None

    for filename in os.listdir(NEEDS_ACTION_DIR):
        if filename.startswith("EMAIL_") and source_filename in filename:
            return os.path.join(NEEDS_ACTION_DIR, filename)
    return None


def update_plan_status(plan_filepath, new_status):
    """Update the status field in a PLAN file."""
    try:
        with open(plan_filepath, "r", encoding="utf-8") as f:
            content = f.read()

        # Replace status line
        if "status:" in content:
            content = content.replace(
                "status: in_progress", f"status: {new_status}"
            ).replace(
                "status: pending", f"status: {new_status}"
            ).replace(
                "status: approved_and_processed", f"status: {new_status}"
            )

        with open(plan_filepath, "w", encoding="utf-8") as f:
            f.write(content)

        return True
    except Exception as e:
        print(f"[{get_timestamp()}] Error updating plan status: {e}")
        return False


def move_file_to_done(filepath, filename):
    """Move a file to the Done folder."""
    try:
        os.makedirs(DONE_DIR, exist_ok=True)
        dest_path = os.path.join(DONE_DIR, filename)

        # Check if source file exists
        if not os.path.exists(filepath):
            print(f"[{get_timestamp()}] Source file not found: {filepath}")
            return False

        # Handle duplicate filenames
        if os.path.exists(dest_path):
            base, ext = os.path.splitext(filename)
            counter = 1
            while os.path.exists(dest_path):
                dest_path = os.path.join(DONE_DIR, f"{base}_{counter}{ext}")
                counter += 1

        shutil.move(filepath, dest_path)
        return True
    except Exception as e:
        print(f"[{get_timestamp()}] Error moving file to Done: {e}")
        return False


def move_email_file_to_done(email_filename):
    """Move an EMAIL file to Done folder with proper checks."""
    source = os.path.join(NEEDS_ACTION_DIR, email_filename)
    dest = os.path.join(DONE_DIR, email_filename)

    if os.path.exists(source):
        os.makedirs(DONE_DIR, exist_ok=True)
        shutil.move(source, dest)
        print(f"[{get_timestamp()}] EMAIL moved to Done: {email_filename}")
        return True
    elif os.path.exists(dest):
        print(f"[{get_timestamp()}] EMAIL already in Done: {email_filename}")
        return True
    else:
        print(f"[{get_timestamp()}] EMAIL not found anywhere: {email_filename}")
        return False


def extract_email_address(from_value):
    """Extract email address from 'Name <email@domain.com>' format."""
    if not from_value:
        return "", ""
    
    # Try to extract email from < > format
    match = re.search(r'<(.+?)>', from_value)
    if match:
        email = match.group(1).strip()
        # Extract name part (everything before <)
        name = from_value.split('<')[0].strip()
        return name, email
    
    # No < > found, use whole value as email
    return from_value.strip(), from_value.strip()


def send_email_reply(from_field, subject):
    """Send auto-reply email using Gmail API."""
    try:
        # Extract sender name and email
        sender_name, sender_email = extract_email_address(from_field)

        print(f"[{get_timestamp()}] Extracted sender: {sender_email}")
        print(f"[{get_timestamp()}] Sending reply to: {sender_email}")

        reply_subject = f"Re: {subject}"
        print(f"[{get_timestamp()}] Reply subject: {reply_subject}")

        # Build reply body
        reply_body = f"""Dear {sender_name if sender_name else sender_email},

Thank you for your email regarding: {subject}

We have received your message and will process it shortly.

Best regards,
AI Employee"""

        # Load credentials
        creds = Credentials.from_authorized_user_file(TOKEN_PATH, [
            "https://www.googleapis.com/auth/gmail.send"
        ])

        # Refresh if expired
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())

        # Build Gmail service
        service = build("gmail", "v1", credentials=creds)

        # Create email message using MIMEText
        message = MIMEText(reply_body)
        message['to'] = sender_email
        message['subject'] = reply_subject

        # Encode the message
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode()

        # Send email
        response = service.users().messages().send(
            userId='me',
            body={'raw': raw}
        ).execute()

        print(f"[{get_timestamp()}] Reply sent successfully!")
        print(f"[{get_timestamp()}] Message ID: {response.get('id', 'unknown')}")

        return True

    except Exception as e:
        print(f"[{get_timestamp()}] REPLY FAILED: {e}")
        return False


def append_auto_reply_log(sender):
    """Append auto-reply log entry."""
    today = get_today_date()
    log_filename = f"LOG_{today}.txt"
    log_filepath = os.path.join(LOGS_DIR, log_filename)

    timestamp = get_timestamp()
    log_entry = f"[{timestamp}] - AUTO-REPLY sent to: {sender}\n"

    try:
        os.makedirs(LOGS_DIR, exist_ok=True)
        with open(log_filepath, "a", encoding="utf-8") as f:
            f.write(log_entry)
    except Exception as e:
        print(f"[{get_timestamp()}] Error writing auto-reply log: {e}")


def append_file_approved_log(filename):
    """Append file approval log entry."""
    today = get_today_date()
    log_filename = f"LOG_{today}.txt"
    log_filepath = os.path.join(LOGS_DIR, log_filename)

    timestamp = get_timestamp()
    log_entry = f"[{timestamp}] - FILE approved: {filename}\n"

    try:
        os.makedirs(LOGS_DIR, exist_ok=True)
        with open(log_filepath, "a", encoding="utf-8") as f:
            f.write(log_entry)
    except Exception as e:
        print(f"[{get_timestamp()}] Error writing file approval log: {e}")


def append_rejected_log(filename):
    """Append rejected file log entry."""
    today = get_today_date()
    log_filename = f"LOG_{today}.txt"
    log_filepath = os.path.join(LOGS_DIR, log_filename)

    timestamp = get_timestamp()
    log_entry = f"[{timestamp}] - REJECTED: {filename}\n"

    try:
        os.makedirs(LOGS_DIR, exist_ok=True)
        with open(log_filepath, "a", encoding="utf-8") as f:
            f.write(log_entry)
    except Exception as e:
        print(f"[{get_timestamp()}] Error writing rejected log: {e}")


def update_dashboard():
    """Update Dashboard.md with current counts."""
    try:
        # Count files in each folder
        needs_action_count = 0
        if os.path.exists(NEEDS_ACTION_DIR):
            needs_action_count = len([
                f for f in os.listdir(NEEDS_ACTION_DIR)
                if f.endswith(".md") and not f.startswith("PLAN_")
            ])

        pending_approval_count = 0
        if os.path.exists(PENDING_APPROVAL_DIR):
            pending_approval_count = len([
                f for f in os.listdir(PENDING_APPROVAL_DIR)
                if f.endswith(".md")
            ])

        approved_count = 0
        if os.path.exists(APPROVED_DIR):
            approved_count = len([
                f for f in os.listdir(APPROVED_DIR)
                if f.endswith(".md")
            ])

        done_count = 0
        if os.path.exists(DONE_DIR):
            done_count = len([
                f for f in os.listdir(DONE_DIR)
                if f.endswith(".md")
            ])

        rejected_count = 0
        if os.path.exists(REJECTED_DIR):
            rejected_count = len([
                f for f in os.listdir(REJECTED_DIR)
                if f.endswith(".md")
            ])

        # Total tasks pending
        tasks_pending = needs_action_count + pending_approval_count

        # Read existing dashboard
        dashboard_content = ""
        recent_activity = []

        if os.path.exists(DASHBOARD_PATH):
            with open(DASHBOARD_PATH, "r", encoding="utf-8") as f:
                dashboard_content = f.read()

            # Extract existing recent activity
            if "## Recent Activity" in dashboard_content:
                parts = dashboard_content.split("## Recent Activity")
                if len(parts) > 1:
                    activity_section = parts[1].strip()
                    lines = activity_section.split("\n")
                    for line in lines:
                        line = line.strip()
                        if line.startswith("- [") and len(recent_activity) < 9:
                            recent_activity.append(line)

        # Add new activity entry
        new_entry = f"- [{get_timestamp()}] Dashboard updated"
        recent_activity.insert(0, new_entry)

        # Limit to 10 entries
        recent_activity = recent_activity[:10]

        # Build new dashboard content
        new_dashboard = f"""# Employee Vault Dashboard

**Last Updated:** {get_timestamp()}

## Quick Stats
- **Tasks Pending:** {tasks_pending}
- **Pending Approval:** {pending_approval_count}
- **Needs Action:** {needs_action_count}

## Folder Status
| Folder | Count |
|--------|-------|
| Inbox | Pending |
| Needs_Action | {needs_action_count} |
| Pending_Approval | {pending_approval_count} |
| Approved | {approved_count} |
| Done | {done_count} |
| Rejected | {rejected_count} |

## Recent Activity
{chr(10).join(recent_activity)}

## System Status
- File Watcher: Active
- Gmail Watcher: Active
- Orchestrator: Active
"""

        with open(DASHBOARD_PATH, "w", encoding="utf-8") as f:
            f.write(new_dashboard)

        return True
    except Exception as e:
        print(f"[{get_timestamp()}] Error updating dashboard: {e}")
        return False


def append_log(filename, file_type, priority):
    """Append log entry to daily log file."""
    today = get_today_date()
    log_filename = f"LOG_{today}.txt"
    log_filepath = os.path.join(LOGS_DIR, log_filename)

    timestamp = get_timestamp()
    log_entry = f"[{timestamp}] - ORCHESTRATOR: Processed {filename} - Type: {file_type} - Priority: {priority}\n"

    try:
        os.makedirs(LOGS_DIR, exist_ok=True)
        with open(log_filepath, "a", encoding="utf-8") as f:
            f.write(log_entry)
    except Exception as e:
        print(f"[{get_timestamp()}] Error writing log: {e}")


def process_file(filepath, filename):
    """Process a single .md file from Needs_Action."""
    print(f"[{get_timestamp()}] Processing: {filename}")

    try:
        # Read file content
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()

        # Detect type and priority
        file_type = detect_file_type(content)
        priority = detect_priority(content)

        # Console output
        print(f"[{get_timestamp()}] NEW ITEM: {filename} - Type: {file_type} - Priority: {priority}")

        # Create plan file
        plan_filename = create_plan_file(filename, file_type, priority, content)
        if plan_filename:
            print(f"[{get_timestamp()}] Plan created: {plan_filename}")

        # Create approval file if HIGH priority
        approval_filename = None
        if priority == "HIGH":
            approval_filename = create_approval_file(filename, file_type, priority, content)
            if approval_filename:
                print(f"[{get_timestamp()}] Approval required: {approval_filename}")

        # Update dashboard
        update_dashboard()

        # Append log
        append_log(filename, file_type, priority)

        # Mark as processed
        save_processed_item(filename)

        print(f"[{get_timestamp()}] Processing complete for: {filename}")

    except Exception as e:
        print(f"[{get_timestamp()}] Error processing file {filename}: {e}")


def process_approved_file(filepath, filename):
    """Process an approved file from Approved folder."""
    print(f"[{get_timestamp()}] APPROVED: {filename} detected")
    print(f"[{get_timestamp()}] Processing approval...")

    try:
        # Read approval file content
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()

        # Extract approval details
        details = extract_approval_details(content)
        source_file = details.get("source_file", "")
        file_type = details.get("type", "unknown")

        print(f"[{get_timestamp()}] Source file: {source_file}, Type: {file_type}")

        # Process based on type
        if file_type == "email":
            # Read original EMAIL file to get sender details
            email_from = ""
            email_subject = ""
            
            if source_file:
                email_path = find_related_email_file(source_file)
                if not email_path:
                    # Try to find in Done folder
                    done_email_path = os.path.join(DONE_DIR, source_file)
                    if os.path.exists(done_email_path):
                        email_path = done_email_path
                
                if email_path and os.path.exists(email_path):
                    try:
                        with open(email_path, "r", encoding="utf-8") as f:
                            email_content = f.read()
                        email_details = extract_email_details(email_content)
                        email_from = email_details.get("from", "")
                        email_subject = email_details.get("subject", "")
                    except Exception as e:
                        print(f"[{get_timestamp()}] Error reading email file: {e}")
            
            # Fallback to approval file details
            if not email_from:
                email_from = details.get("from", "")
            if not email_subject:
                email_subject = details.get("subject", "")
            
            # Send auto-reply
            if email_from:
                send_email_reply(email_from, email_subject)
                append_auto_reply_log(email_from)
            else:
                print(f"[{get_timestamp()}] No sender found, skipping auto-reply")

        elif file_type == "file_drop":
            # Just log
            append_file_approved_log(filename)
            print(f"[{get_timestamp()}] FILE approved: {filename}")

        # Find and update related PLAN file
        if source_file:
            plan_path = find_related_plan(source_file)
            if plan_path:
                update_plan_status(plan_path, "approved_and_processed")
                print(f"[{get_timestamp()}] PLAN updated: {os.path.basename(plan_path)}")

            # Find and move related EMAIL file to Done
            email_path = find_related_email_file(source_file)
            if email_path:
                email_filename = os.path.basename(email_path)
                move_email_file_to_done(email_filename)

        # Move approval file to Done
        if move_file_to_done(filepath, filename):
            print(f"[{get_timestamp()}] Done: {filename} moved to Done")

        # Update dashboard
        update_dashboard()

        # Mark as processed
        save_processed_item(filename)

        print(f"[{get_timestamp()}] Approval processing complete for: {filename}")

    except Exception as e:
        print(f"[{get_timestamp()}] Error processing approved file {filename}: {e}")


def process_rejected_file(filepath, filename):
    """Process a rejected file from Rejected folder."""
    print(f"[{get_timestamp()}] REJECTED: {filename} detected")

    try:
        # Read rejection file content to find source_file
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()

        details = extract_approval_details(content)
        source_file = details.get("source_file", "")

        # Find and update related PLAN file
        if source_file:
            plan_path = find_related_plan(source_file)
            if plan_path:
                update_plan_status(plan_path, "rejected")
                print(f"[{get_timestamp()}] PLAN updated: {os.path.basename(plan_path)} - status: rejected")

            # Find and move related EMAIL file to Done
            email_path = find_related_email_file(source_file)
            if email_path:
                email_filename = os.path.basename(email_path)
                move_email_file_to_done(email_filename)

        # Move rejection file to Done
        if move_file_to_done(filepath, filename):
            print(f"[{get_timestamp()}] Done: {filename} moved to Done")

        # Log rejection
        append_rejected_log(filename)

        # Update dashboard
        update_dashboard()

        # Mark as processed
        save_processed_item(filename)

        print(f"[{get_timestamp()}] Rejection processing complete for: {filename}")

    except Exception as e:
        print(f"[{get_timestamp()}] Error processing rejected file {filename}: {e}")


class NeedsActionHandler(FileSystemEventHandler):
    """Handler for file system events in Needs_Action folder."""

    def __init__(self, processed_items):
        super().__init__()
        self.processed_items = processed_items

    def on_created(self, event):
        """Handle file creation events."""
        if event.is_directory:
            return

        filepath = event.src_path
        filename = os.path.basename(filepath)

        # Skip non-.md files
        if not filename.endswith(".md"):
            return

        # Skip PLAN_ files (avoid loop)
        if filename.startswith("PLAN_"):
            return

        # Skip already processed files
        if filename in self.processed_items:
            return

        # Small delay to ensure file is fully written
        time.sleep(0.5)

        # Process the file
        process_file(filepath, filename)

        # Add to processed items
        self.processed_items.add(filename)


class ApprovedHandler(FileSystemEventHandler):
    """Handler for file system events in Approved folder."""

    def __init__(self, processed_items):
        super().__init__()
        self.processed_items = processed_items

    def on_created(self, event):
        """Handle file creation events."""
        if event.is_directory:
            return

        filepath = event.src_path
        filename = os.path.basename(filepath)

        # Skip non-.md files
        if not filename.endswith(".md"):
            return

        # Skip already processed files
        if filename in self.processed_items:
            return

        # Small delay to ensure file is fully written
        time.sleep(0.5)

        # Process the approved file
        process_approved_file(filepath, filename)

        # Add to processed items
        self.processed_items.add(filename)


class RejectedHandler(FileSystemEventHandler):
    """Handler for file system events in Rejected folder."""

    def __init__(self, processed_items):
        super().__init__()
        self.processed_items = processed_items

    def on_created(self, event):
        """Handle file creation events."""
        if event.is_directory:
            return

        filepath = event.src_path
        filename = os.path.basename(filepath)

        # Skip non-.md files
        if not filename.endswith(".md"):
            return

        # Skip already processed files
        if filename in self.processed_items:
            return

        # Small delay to ensure file is fully written
        time.sleep(0.5)

        # Process the rejected file
        process_rejected_file(filepath, filename)

        # Add to processed items
        self.processed_items.add(filename)


def main():
    """Main function - start watchdog observers."""
    print(f"[{get_timestamp()}] Orchestrator started - Watching Needs_Action, Approved, Rejected...")

    # Ensure directories exist
    os.makedirs(NEEDS_ACTION_DIR, exist_ok=True)
    os.makedirs(PLANS_DIR, exist_ok=True)
    os.makedirs(PENDING_APPROVAL_DIR, exist_ok=True)
    os.makedirs(APPROVED_DIR, exist_ok=True)
    os.makedirs(REJECTED_DIR, exist_ok=True)
    os.makedirs(DONE_DIR, exist_ok=True)
    os.makedirs(LOGS_DIR, exist_ok=True)

    # Load processed items
    processed_items = load_processed_items()
    print(f"[{get_timestamp()}] Loaded {len(processed_items)} previously processed items.")

    # Create observers
    observer = Observer()

    # Needs_Action watcher
    needs_action_handler = NeedsActionHandler(processed_items)
    observer.schedule(needs_action_handler, NEEDS_ACTION_DIR, recursive=False)
    print(f"[{get_timestamp()}] Watching: Needs_Action")

    # Approved watcher
    approved_handler = ApprovedHandler(processed_items)
    observer.schedule(approved_handler, APPROVED_DIR, recursive=False)
    print(f"[{get_timestamp()}] Watching: Approved")

    # Rejected watcher
    rejected_handler = RejectedHandler(processed_items)
    observer.schedule(rejected_handler, REJECTED_DIR, recursive=False)
    print(f"[{get_timestamp()}] Watching: Rejected")

    # Start observer
    observer.start()
    print(f"[{get_timestamp()}] All watchers active. Monitoring for new .md files...")

    try:
        while True:
            time.sleep(WATCH_INTERVAL)
    except KeyboardInterrupt:
        print(f"\n[{get_timestamp()}] Orchestrator stopped by user.")
        observer.stop()
    except Exception as e:
        print(f"[{get_timestamp()}] Unexpected error: {e}")
        observer.stop()

    observer.join()


if __name__ == "__main__":
    main()
