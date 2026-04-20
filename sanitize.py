#!/usr/bin/env python3
"""Sanitize n8n workflow JSON for public sharing — remove secrets, credentials, env-specific IDs."""
import json
import copy
import sys

PLACEHOLDERS = {
    # Google Sheet ID (used in Node 9, 18, 21a)
    '1pgIw2WWz9BjAjs3gUHFCX3QIm1ninLqcoi3sSlpYaAs': 'REPLACE_WITH_YOUR_SHEET_ID',
    # Apps Script deployment URL (Node 11)
    'AKfycbwDr6EeWe-q082pFRIRqI8-7yk3KoAnXKsiVMxpj5zAhCpGFAq8qSrCHOmbIC0HU0ywGA': 'REPLACE_WITH_YOUR_APPS_SCRIPT_ID',
    # Telegram chat_id (Node 18b, 20, 21) — owner's personal chat ID
    '1804703602': 'REPLACE_WITH_YOUR_TELEGRAM_CHAT_ID',
}

CRED_PLACEHOLDER = {
    'gmailOAuth2': {'id': 'REPLACE_GMAIL_OAUTH_ID', 'name': 'Your Gmail OAuth'},
    'anthropicApi': {'id': 'REPLACE_ANTHROPIC_API_ID', 'name': 'Your Anthropic API'},
    'googleSheetsOAuth2Api': {'id': 'REPLACE_GSHEETS_OAUTH_ID', 'name': 'Your Google Sheets OAuth'},
    'googleDriveOAuth2Api': {'id': 'REPLACE_GDRIVE_OAUTH_ID', 'name': 'Your Google Drive OAuth'},
    'oAuth2Api': {'id': 'REPLACE_FA_OAUTH_ID', 'name': 'Your FlowAccount Sandbox OAuth'},
    'telegramApi': {'id': 'REPLACE_TELEGRAM_API_ID', 'name': 'Your Telegram Bot API'},
    'httpHeaderAuth': {'id': 'REPLACE_HTTP_HEADER_AUTH_ID', 'name': 'Your HTTP Header Auth'},
}

STRIP_TOP_LEVEL = [
    'id', 'active', 'triggerCount', 'versionId',
    'activeVersionId', 'versionCounter', 'activeVersion',
    'isArchived', 'description',
    'createdAt', 'updatedAt', 'meta', 'tags',
    'shared', 'pinData', 'staticData',
]


def sanitize(obj):
    """Recursively replace hardcoded secrets with placeholders."""
    if isinstance(obj, dict):
        for k, v in list(obj.items()):
            obj[k] = sanitize(v)
        return obj
    if isinstance(obj, list):
        return [sanitize(x) for x in obj]
    if isinstance(obj, str):
        for secret, ph in PLACEHOLDERS.items():
            if secret in obj:
                obj = obj.replace(secret, ph)
        return obj
    return obj


def main():
    with open('workflow-raw.json') as f:
        wf = json.load(f)

    # Strip top-level env fields
    for key in STRIP_TOP_LEVEL:
        wf.pop(key, None)

    # Replace credentials in every node
    for node in wf.get('nodes', []):
        if 'credentials' in node:
            new_creds = {}
            for cred_type, cred_val in node['credentials'].items():
                ph = CRED_PLACEHOLDER.get(
                    cred_type,
                    {'id': f'REPLACE_{cred_type.upper()}_ID', 'name': f'Your {cred_type}'}
                )
                new_creds[cred_type] = ph
            node['credentials'] = new_creds
        # Remove webhookId if any (env specific)
        node.pop('webhookId', None)

    # Sanitize strings recursively
    wf = sanitize(wf)

    # Write sanitized output
    with open('workflow.json', 'w') as f:
        json.dump(wf, f, indent=2, ensure_ascii=False)

    print(f"Sanitized workflow saved to workflow.json")
    print(f"  nodes: {len(wf.get('nodes', []))}")
    print(f"  connections: {len(wf.get('connections', {}))}")

    # Verify no secrets leaked
    with open('workflow.json') as f:
        raw = f.read()
    for secret in PLACEHOLDERS:
        if secret in raw:
            print(f"  ⚠️  SECRET STILL PRESENT: {secret[:20]}...")
            sys.exit(1)
    print("  ✓ All secrets replaced with placeholders")


if __name__ == '__main__':
    main()
