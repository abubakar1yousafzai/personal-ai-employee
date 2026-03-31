---
name: file-processing
version: 1.0
description: Detects new files in Inbox, checks priority, creates action files in Needs_Action
triggers:
  - "process inbox"
  - "check inbox"
  - "new file"
  - "inbox mein file hai"
---

# File Processing Skill

## Purpose
When a new file appears in Inbox folder, this skill:
1. Reads the file details
2. Checks priority based on filename keywords
3. Creates a proper .md action file in Needs_Action folder
4. Logs the action in Logs folder

## Project Paths
- Inbox: D:\Hackathon-Projects\Hackathon-0\AI_Employee_Vault\AI_Employee\Inbox\
- Needs_Action: D:\Hackathon-Projects\Hackathon-0\AI_Employee_Vault\AI_Employee\Needs_Action\
- Logs: D:\Hackathon-Projects\Hackathon-0\AI_Employee_Vault\AI_Employee\Logs\

## Priority Rules
Check filename for these keywords (case insensitive):
- urgent, invoice, payment, asap, help = HIGH priority
- Anything else = NORMAL priority

## Action File Format
Create FILE_[originalname]_[timestamp].md in Needs_Action with:
- type: file_drop
- original_filename
- file_size in KB
- detected_at datetime
- priority: HIGH or NORMAL
- status: pending
- Suggested Actions checklist
- Priority Reason explanation

## Log Format
Append to Logs\LOG_[today].txt:
[timestamp] - Detected: [filename] - Priority: [HIGH/NORMAL]

## Rules
- Never delete original file from Inbox
- Always use encoding='utf-8' when writing files
- Always log every action
- If file already processed, skip it
