---
name: dashboard-updater
version: 1.0
description: Updates Dashboard.md with real counts from Needs_Action and Done folders
triggers:
  - "update dashboard"
  - "dashboard update karo"
  - "dashboard refresh"
  - "stats update karo"
---

# Dashboard Updater Skill

## Purpose
This skill updates Dashboard.md with current real data:
- Count of pending tasks in Needs_Action
- Count of completed tasks in Done
- Most recent activity
- Current timestamp

## Project Paths
- Dashboard: D:\Hackathon-Projects\Hackathon-0\AI_Employee_Vault\AI_Employee\Dashboard.md
- Needs_Action: D:\Hackathon-Projects\Hackathon-0\AI_Employee_Vault\AI_Employee\Needs_Action\
- Done: D:\Hackathon-Projects\Hackathon-0\AI_Employee_Vault\AI_Employee\Done\

## Steps To Follow
1. Count all files in Needs_Action folder
2. Count all files in Done folder
3. Get current date and time
4. Find most recent file in Needs_Action
5. Update Dashboard.md with these values:
   - last_updated = now
   - Tasks Pending = Needs_Action count
   - Tasks Done = Done count
   - Recent Activity = most recent filename

## Dashboard.md Location
D:\Hackathon-Projects\Hackathon-0\AI_Employee_Vault\AI_Employee\Dashboard.md

## Rules
- Always use encoding='utf-8'
- Never delete Dashboard.md
- If Needs_Action is empty, write 0
- If Done is empty, write 0
- Always print updated content after writing
