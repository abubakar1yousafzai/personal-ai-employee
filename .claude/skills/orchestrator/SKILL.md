---
name: orchestrator
version: 1.0
description: Master orchestrator that processes Needs_Action files and creates intelligent plans
triggers:
  - "run orchestrator"
  - "process needs action"
  - "orchestrator chalao"
  - "process pending items"
---

# Orchestrator Skill

## Purpose
Master script that:
1. Watches Needs_Action folder
2. Creates intelligent Plan.md files
3. Handles Human-in-Loop approvals
4. Sends auto-replies via Gmail MCP

## Script Location
D:\Hackathon-Projects\Hackathon-0\AI_Employee_Vault\AI_Employee\orchestrator.py

## Watches These Folders
- Needs_Action: New items to process
- Approved: Items approved by human
- Rejected: Items rejected by human

## Creates Files In
- Plans: Intelligent plan files
- Pending_Approval: HIGH priority items
- Done: Completed items
- Logs: Activity logs

## Flow
Needs_Action → Plan created → HIGH priority → Pending_Approval
                                             → Human approves → Auto reply sent → Done
                           → NORMAL priority → Done directly

## Rules
- Never process same file twice
- Always create plan before action
- HIGH priority always needs approval
- Log every action
