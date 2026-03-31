---
name: task-completer
version: 1.0
description: Moves completed task files from Needs_Action to Done folder
triggers:
  - "task complete karo"
  - "done mein move karo"
  - "mark as done"
  - "kaam ho gaya"
---

# Task Completer Skill

## Purpose
When a task in Needs_Action is finished, this skill:
1. Updates the .md file status from "pending" to "completed"
2. Moves the file from Needs_Action to Done folder
3. Updates Dashboard automatically

## Project Paths
- Needs_Action: D:\Hackathon-Projects\Hackathon-0\AI_Employee_Vault\AI_Employee\Needs_Action\
- Done: D:\Hackathon-Projects\Hackathon-0\AI_Employee_Vault\AI_Employee\Done\
- Dashboard: D:\Hackathon-Projects\Hackathon-0\AI_Employee_Vault\AI_Employee\Dashboard.md

## Steps To Follow
1. List all files in Needs_Action folder
2. Ask which file to mark as complete
   OR if filename is provided, use that directly
3. Open that .md file
4. Change status: pending → status: completed
5. Add completed_at: [current datetime]
6. Move file to Done folder
7. Update Dashboard.md counts

## File Status Update
Change this line in the .md file:
status: pending
To:
status: completed
completed_at: [current datetime]

## Rules
- Never delete files, only move them
- Always update status before moving
- Always update Dashboard after moving
- Always use encoding='utf-8'
- Confirm to user which file was moved
