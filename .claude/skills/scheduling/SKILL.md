---
name: scheduling
version: 1.0
description: Windows Task Scheduler setup for automatic AI Employee startup
triggers:
  - "setup scheduling"
  - "auto start karo"
  - "scheduling setup"
  - "task scheduler"
---

# Scheduling Skill

## Purpose
Automatically start all AI Employee scripts
on Windows system startup using Task Scheduler.

## Script Location
D:\Hackathon-Projects\Hackathon-0\AI_Employee_Vault\AI_Employee\setup_scheduler.py

## Scheduled Tasks
1. AI_Employee_Gmail_Watcher - starts on boot
2. AI_Employee_Orchestrator - starts on boot
3. AI_Employee_Dashboard_Update - every 30 minutes

## Manual Start
Run: start_ai_employee.bat

## Manual Stop
Run: stop_ai_employee.bat

## Rules
- All scripts run in background
- Logs available in Logs folder
- Dashboard updates every 30 minutes
