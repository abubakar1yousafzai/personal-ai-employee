---
name: whatsapp-watcher
version: 1.0
description: Monitors WhatsApp Web for new messages and creates action files
triggers:
  - "check whatsapp"
  - "whatsapp messages"
  - "whatsapp check karo"
  - "new whatsapp messages"
---

# WhatsApp Watcher Skill

## Purpose
Monitor WhatsApp Web for new incoming messages
and create action files in Needs_Action folder.

## Script Location
D:\Hackathon-Projects\Hackathon-0\AI_Employee_Vault\AI_Employee\whatsapp_watcher.py

## How It Works
- Uses Playwright to automate WhatsApp Web
- Detects new messages every 30 seconds
- Creates WHATSAPP_[sender]_[timestamp].md in Needs_Action

## Priority Keywords
urgent, invoice, payment, asap, help, order, price, quote = HIGH
Everything else = NORMAL

## Session
- Saves session to whatsapp_session folder
- QR scan only needed once

## Rules
- Never process same message twice
- Always log activity
- Skip group chats
