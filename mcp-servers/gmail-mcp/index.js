#!/usr/bin/env node
/**
 * Gmail MCP Server
 * Provides Gmail API tools via Model Context Protocol
 */

import { Server } from "@modelcontextprotocol/sdk/server/index.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import {
  CallToolRequestSchema,
  ListToolsRequestSchema,
} from "@modelcontextprotocol/sdk/types.js";
import { google } from "googleapis";
import { readFileSync, writeFileSync, existsSync } from "fs";
import { join, dirname } from "path";
import { fileURLToPath } from "url";

// Configuration paths
const __dirname = dirname(fileURLToPath(import.meta.url));
const BASE_DIR = join(__dirname, "..", "..");
const CREDENTIALS_PATH = join(BASE_DIR, "credentials.json");
const TOKEN_PATH = join(BASE_DIR, "token.json");

// Gmail API scopes
const SCOPES = [
  "https://www.googleapis.com/auth/gmail.send",
  "https://www.googleapis.com/auth/gmail.readonly",
  "https://www.googleapis.com/auth/gmail.modify"
];

// Get current timestamp
function getTimestamp() {
  const now = new Date();
  return now.toISOString().replace("T", " ").substring(0, 19);
}

// Load OAuth2 credentials
async function loadCredentials() {
  try {
    if (!existsSync(CREDENTIALS_PATH)) {
      throw new Error(`credentials.json not found at ${CREDENTIALS_PATH}`);
    }
    const credentials = JSON.parse(readFileSync(CREDENTIALS_PATH, "utf-8"));
    return credentials;
  } catch (error) {
    console.error(`[${getTimestamp()}] Error loading credentials: ${error.message}`);
    throw error;
  }
}

// Get OAuth2 client with existing token
async function getOAuth2Client() {
  try {
    const credentials = await loadCredentials();
    const { client_secret, client_id, redirect_uris } = credentials.installed || credentials.web;
    
    const oauth2Client = new google.auth.OAuth2(
      client_id,
      client_secret,
      redirect_uris[0]
    );
    
    // Load existing token
    if (existsSync(TOKEN_PATH)) {
      const token = JSON.parse(readFileSync(TOKEN_PATH, "utf-8"));
      oauth2Client.setCredentials(token);
      console.log(`[${getTimestamp()}] Loaded existing token.json`);
    } else {
      throw new Error(`token.json not found at ${TOKEN_PATH}. Please authenticate first.`);
    }
    
    return oauth2Client;
  } catch (error) {
    console.error(`[${getTimestamp()}] Error getting OAuth2 client: ${error.message}`);
    throw error;
  }
}

// Get Gmail service
async function getGmailService() {
  try {
    const auth = await getOAuth2Client();
    const gmail = google.gmail({ version: "v1", auth });
    return gmail;
  } catch (error) {
    console.error(`[${getTimestamp()}] Error getting Gmail service: ${error.message}`);
    throw error;
  }
}

// Tool: send_email
async function sendEmail(params) {
  const { to, subject, body } = params;
  
  try {
    console.log(`[${getTimestamp()}] Tool called: send_email`);
    
    const gmail = await getGmailService();
    
    // Create email message
    const message = [
      "Content-Type: text/plain; charset=utf-8",
      "MIME-Version: 1.0",
      "To: " + to,
      "Subject: " + subject,
      "",
      body
    ].join("\n");
    
    const encodedMessage = Buffer.from(message)
      .toString("base64")
      .replace(/\+/g, "-")
      .replace(/\//g, "_")
      .replace(/=+$/, "");
    
    // Send email
    const response = await gmail.users.messages.send({
      userId: "me",
      requestBody: {
        raw: encodedMessage
      }
    });
    
    console.log(`[${getTimestamp()}] Result: success - Email sent to ${to}`);
    return {
      success: true,
      message: `Email sent successfully to ${to}`,
      messageId: response.data.id
    };
  } catch (error) {
    console.log(`[${getTimestamp()}] Result: failure - ${error.message}`);
    return {
      success: false,
      error: error.message
    };
  }
}

// Tool: read_email
async function readEmail(params) {
  const { message_id } = params;
  
  try {
    console.log(`[${getTimestamp()}] Tool called: read_email`);
    
    const gmail = await getGmailService();
    
    // Get message
    const response = await gmail.users.messages.get({
      userId: "me",
      id: message_id,
      format: "full"
    });
    
    const message = response.data;
    const headers = message.payload?.headers || [];
    
    let from = "";
    let subject = "";
    let date = "";
    
    for (const header of headers) {
      if (header.name === "From") from = header.value;
      if (header.name === "Subject") subject = header.value;
      if (header.name === "Date") date = header.value;
    }
    
    // Extract body
    let body = "";
    const parts = message.payload?.parts || [];
    
    if (parts.length > 0) {
      // Multipart message
      for (const part of parts) {
        if (part.mimeType === "text/plain") {
          const data = part.body?.data || "";
          body = Buffer.from(data, "base64url").toString("utf-8");
          break;
        }
      }
    } else {
      // Single part message
      const data = message.payload?.body?.data || "";
      body = Buffer.from(data, "base64url").toString("utf-8");
    }
    
    // Use snippet if no body
    if (!body && message.snippet) {
      body = Buffer.from(message.snippet, "base64url").toString("utf-8");
    }
    
    console.log(`[${getTimestamp()}] Result: success`);
    return {
      success: true,
      from,
      subject,
      body,
      date
    };
  } catch (error) {
    console.log(`[${getTimestamp()}] Result: failure - ${error.message}`);
    return {
      success: false,
      error: error.message
    };
  }
}

// Tool: list_unread
async function listUnread(params) {
  const { max_results = 10 } = params || {};
  
  try {
    console.log(`[${getTimestamp()}] Tool called: list_unread`);
    
    const gmail = await getGmailService();
    
    // List unread messages
    const response = await gmail.users.messages.list({
      userId: "me",
      q: "is:unread",
      maxResults: Math.min(max_results, 100)
    });
    
    const messages = response.data.messages || [];
    const emails = [];
    
    for (const msg of messages) {
      try {
        const detail = await gmail.users.messages.get({
          userId: "me",
          id: msg.id,
          format: "metadata",
          metadataHeaders: ["From", "Subject", "Date"]
        });
        
        const headers = detail.data.payload?.headers || [];
        let from = "";
        let subject = "";
        let date = "";
        
        for (const header of headers) {
          if (header.name === "From") from = header.value;
          if (header.name === "Subject") subject = header.value;
          if (header.name === "Date") date = header.value;
        }
        
        emails.push({
          id: msg.id,
          from,
          subject,
          date
        });
      } catch (error) {
        console.error(`[${getTimestamp()}] Error fetching message ${msg.id}: ${error.message}`);
      }
    }
    
    console.log(`[${getTimestamp()}] Result: success - Found ${emails.length} unread emails`);
    return {
      success: true,
      count: emails.length,
      emails
    };
  } catch (error) {
    console.log(`[${getTimestamp()}] Result: failure - ${error.message}`);
    return {
      success: false,
      error: error.message
    };
  }
}

// Tool: reply_email
async function replyEmail(params) {
  const { message_id, body } = params;
  
  try {
    console.log(`[${getTimestamp()}] Tool called: reply_email`);
    
    const gmail = await getGmailService();
    
    // Get original message to extract thread ID and recipient
    const originalMessage = await gmail.users.messages.get({
      userId: "me",
      id: message_id,
      format: "metadata",
      metadataHeaders: ["From", "Subject"]
    });
    
    const headers = originalMessage.data.payload?.headers || [];
    let from = "";
    let subject = "";
    
    for (const header of headers) {
      if (header.name === "From") from = header.value;
      if (header.name === "Subject") subject = header.value;
    }
    
    // Extract email address from "From" header
    const emailMatch = from.match(/<([^>]+)>/);
    const to = emailMatch ? emailMatch[1] : from.trim();
    
    // Add "Re:" to subject if not already present
    const replySubject = subject.startsWith("Re:") ? subject : `Re: ${subject}`;
    
    // Create reply message with In-Reply-To and References headers
    const message = [
      "Content-Type: text/plain; charset=utf-8",
      "MIME-Version: 1.0",
      "To: " + to,
      "Subject: " + replySubject,
      "In-Reply-To: <" + message_id + ">",
      "References: <" + message_id + ">",
      "",
      body
    ].join("\n");
    
    const encodedMessage = Buffer.from(message)
      .toString("base64")
      .replace(/\+/g, "-")
      .replace(/\//g, "_")
      .replace(/=+$/, "");
    
    // Send reply in the same thread
    const response = await gmail.users.messages.send({
      userId: "me",
      requestBody: {
        raw: encodedMessage,
        threadId: originalMessage.data.threadId
      }
    });
    
    console.log(`[${getTimestamp()}] Result: success - Reply sent to ${to}`);
    return {
      success: true,
      message: `Reply sent successfully to ${to}`,
      messageId: response.data.id
    };
  } catch (error) {
    console.log(`[${getTimestamp()}] Result: failure - ${error.message}`);
    return {
      success: false,
      error: error.message
    };
  }
}

// Create MCP server
const server = new Server(
  {
    name: "gmail-mcp",
    version: "1.0.0",
  },
  {
    capabilities: {
      tools: {},
    },
  }
);

// List available tools
server.setRequestHandler(ListToolsRequestSchema, async () => {
  return {
    tools: [
      {
        name: "send_email",
        description: "Send an email via Gmail API",
        inputSchema: {
          type: "object",
          properties: {
            to: {
              type: "string",
              description: "Recipient email address"
            },
            subject: {
              type: "string",
              description: "Email subject"
            },
            body: {
              type: "string",
              description: "Email body content"
            }
          },
          required: ["to", "subject", "body"]
        }
      },
      {
        name: "read_email",
        description: "Read full email content by message ID",
        inputSchema: {
          type: "object",
          properties: {
            message_id: {
              type: "string",
              description: "Gmail message ID"
            }
          },
          required: ["message_id"]
        }
      },
      {
        name: "list_unread",
        description: "List unread emails from Gmail",
        inputSchema: {
          type: "object",
          properties: {
            max_results: {
              type: "number",
              description: "Maximum number of results (default: 10, max: 100)"
            }
          }
        }
      },
      {
        name: "reply_email",
        description: "Reply to a specific email thread",
        inputSchema: {
          type: "object",
          properties: {
            message_id: {
              type: "string",
              description: "Gmail message ID to reply to"
            },
            body: {
              type: "string",
              description: "Reply body content"
            }
          },
          required: ["message_id", "body"]
        }
      }
    ]
  };
});

// Handle tool calls
server.setRequestHandler(CallToolRequestSchema, async (request) => {
  const { name, arguments: args } = request.params;
  
  try {
    switch (name) {
      case "send_email":
        return { content: [{ type: "text", text: JSON.stringify(await sendEmail(args), null, 2) }] };
      case "read_email":
        return { content: [{ type: "text", text: JSON.stringify(await readEmail(args), null, 2) }] };
      case "list_unread":
        return { content: [{ type: "text", text: JSON.stringify(await listUnread(args), null, 2) }] };
      case "reply_email":
        return { content: [{ type: "text", text: JSON.stringify(await replyEmail(args), null, 2) }] };
      default:
        throw new Error(`Unknown tool: ${name}`);
    }
  } catch (error) {
    console.error(`[${getTimestamp()}] Tool execution error: ${error.message}`);
    return {
      content: [{
        type: "text",
        text: JSON.stringify({ success: false, error: error.message }, null, 2)
      }]
    };
  }
});

// Start server
async function main() {
  console.log(`[${getTimestamp()}] Gmail MCP Server starting...`);
  
  try {
    const transport = new StdioServerTransport();
    await server.connect(transport);
    console.log(`[${getTimestamp()}] Gmail MCP Server started`);
  } catch (error) {
    console.error(`[${getTimestamp()}] Server startup error: ${error.message}`);
    process.exit(1);
  }
}

main().catch((error) => {
  console.error(`[${getTimestamp()}] Fatal error: ${error.message}`);
  process.exit(1);
});
