# คลังบัญชี (klang-banchee) — n8n Expense Pipeline

> Auto-ingest expense invoices from Gmail → classify → file in Google Drive → log in Google Sheets → push to FlowAccount

Production-ready n8n workflow that watches two Gmail inboxes for vendor invoices (Anthropic, Google, Meta, TikTok, Freepik, etc.), runs rules-based + AI classification, files PDFs by vendor/month in Google Drive, logs metadata to Google Sheets, and creates matching expense entries in FlowAccount with the original receipt attached.

**Scale:** 38 nodes / 42 connections / handles ~20 invoices/day

## Architecture

```
Schedule (daily 9am)
  ├─→ Gmail [inbox A]  ─┐
  └─→ Gmail [inbox B]  ─┤
                         ▼
                      Merge → Dedup + Split
                                │
                         ┌──────┴──────┐
                         ▼             ▼
                    Rules Classify   (AI fallback if rules miss)
                         │
                         ▼
                    PDF Parse Fields (amount, date, VAT, invoice#)
                         │
                         ▼
                    Build Metadata (fileName, folderPath, vendor, owner)
                         │
                         ▼
                    HTTP: Find/Create Folder (Apps Script proxy)
                         │
                         ▼
                    ┌────── FA GET Dedup ──────┐
                    │                           │
              (not in FA)                 (already in FA)
                    │                           │
            FA Build Payload              Mark Read only
                    │
            FA Create Expense
                    │
            FA Restore Binary (attach receipt)
                    │
            FA Attach Receipt
                    │
                    ▼
            Upload GDrive (PDF → folder)
                    ▼
            Mark Read (Gmail)
                    ▼
            Append Log (Google Sheets)
                    ▼
            Telegram Notify (success or pending review)
```

## Prerequisites

**Services:**
- n8n (self-hosted or Cloud) — tested on `n8n@1.x`
- Gmail account(s) — 1-2 inboxes to watch
- Google Drive — for filing PDFs
- Google Sheets — for expense log + vendor map
- Google Apps Script — for `Find/Create Folder` helper
- FlowAccount (Sandbox or Production) — accounting system
- Anthropic API — for AI classification fallback
- Telegram Bot — for notifications

**Required credentials (setup in n8n):**
1. `gmailOAuth2` — Gmail read/modify for each inbox
2. `googleSheetsOAuth2Api` — Read vendor map, write expense log
3. `googleDriveOAuth2Api` — Upload PDFs
4. `anthropicApi` — Claude for AI classification
5. `oAuth2Api` (FlowAccount) — OAuth 2.0 client credentials for FA Sandbox/Production
6. `telegramApi` — Bot token for notifications

## Setup

### 1. Import the workflow

```bash
# Via n8n UI: Settings → Import → Upload workflow.json
# Or via API:
curl -X POST https://your-n8n.example.com/api/v1/workflows \
  -H "X-N8N-API-KEY: $N8N_API_KEY" \
  -H "Content-Type: application/json" \
  -d @workflow.json
```

### 2. Replace placeholders

The sanitized `workflow.json` contains these placeholders you must replace:

| Placeholder | Location | What to set |
|---|---|---|
| `REPLACE_WITH_YOUR_SHEET_ID` | Nodes 9, 18, 21a | Google Sheet ID (the one with `Vendor_Map` and `Expense_Log` tabs) |
| `REPLACE_WITH_YOUR_APPS_SCRIPT_ID` | Node 11 | Apps Script deployment ID for folder lookup |
| `REPLACE_GMAIL_OAUTH_ID` | Gmail nodes | Your `gmailOAuth2` credential |
| `REPLACE_GSHEETS_OAUTH_ID` | Sheets nodes | Your `googleSheetsOAuth2Api` credential |
| `REPLACE_GDRIVE_OAUTH_ID` | Drive nodes | Your `googleDriveOAuth2Api` credential |
| `REPLACE_ANTHROPIC_API_ID` | Node 8 AI | Your `anthropicApi` credential |
| `REPLACE_FA_OAUTH_ID` | FA HTTP nodes | Your FlowAccount `oAuth2Api` credential |
| `REPLACE_TELEGRAM_API_ID` | Telegram nodes | Your `telegramApi` credential |

### 3. Google Sheet schema

Create a Google Sheet with two tabs:

**Tab: `Vendor_Map`** — vendor → account mapping
| vendor_keyword | debit_id | credit_id | expense_type |
|---|---|---|---|
| software_applications | 53113 | 21399 | ai_services |
| marketing_&_advertising | 53029 | 21399 | marketing |
| bank_charges | 54001 | 21399 | banking |

**Tab: `Expense_Log`** — audit trail
| date | email_from | gdrive_file_link | amount_original | currency | vendor_keyword | expense_type | debit_id | credit_id | file_name | folder_path | fa_entry_id | doc_date | doc_date_source | doc_date_fallback |

### 4. Apps Script helper

Deploy this as a Web App (execute as owner, access anyone with link):

```javascript
function doGet(e) {
  const path = e.parameter.path;  // e.g. "Expense Data/Niwat/Anthropic/Anthropic_2025-04"
  const parts = path.split('/');
  let folder = DriveApp.getRootFolder();
  for (const name of parts) {
    const it = folder.getFoldersByName(name);
    folder = it.hasNext() ? it.next() : folder.createFolder(name);
  }
  return ContentService.createTextOutput(JSON.stringify({ folderId: folder.getId() }))
    .setMimeType(ContentService.MimeType.JSON);
}
```

### 5. FlowAccount setup

Use the **Sandbox** endpoint first (`https://openapi.flowaccount.com/test/...`).
Switch to production URL (`https://openapi.flowaccount.com/v1/...`) after testing.

## Key design notes

- **Dual Gmail inboxes:** Two separate trigger paths merge into one pipeline. Scale to N inboxes by cloning the `Gmail → Get` pair.
- **Rules-first, AI fallback:** Rules classifier matches ~80% of vendors by domain. AI only runs when rules miss → lower cost.
- **PDF parse wins over email parse:** Amount/date extracted from PDF text takes priority over email subject/snippet heuristics.
- **FA deduplication:** Before creating an expense, `FA GET Dedup` queries the last 50 expenses. If a matching vendor+amount+date is found, skip create.
- **Graceful degradation:** Items with no parseable amount get `amount=0` → FA POST errors → operator investigates (instead of silently recording wrong values).
- **pairedItem auto-resolve:** Cross-node references (`$('NodeName').item.json`) respect n8n's item chain tracking through splits/filters.

## Known warnings (non-blocking)

- Several nodes have outdated `typeVersion` — upgrade when convenient
- Optional chaining (`?.`) in expressions triggers warnings but works at runtime
- Long linear chain (30 nodes) — consider breaking into sub-workflows for maintainability

## License

MIT — use freely, adapt for your org's accounting flow.

## Credits

Built by [O-Agent Co., Ltd.](https://o-agent.com) for internal expense automation. Contributions welcome.
