# Setup — theos-leads-bot

This bot owns **WhatsApp lead intake → Google Sheets reconciliation** for the
Theos leads tracker. It is the only automated writer to the Sheets tracker
(per the split agreed with the JOY desktop companion: JOY reads the tracker
and owns desktop reminders; this bot owns WhatsApp intake and writes).

Runs in two parts:
1. **Webhook service** (`src/whatsapp_webhook.py`) — always-on, receives
   WhatsApp Cloud API messages, appends them to a "Raw Intake" tab in the
   Google Sheet. Deploy this to any always-on host (Render/Fly.io/Railway/a
   VPS) — GitHub Actions cannot receive inbound webhooks.
2. **Reconciliation job** (`src/reconcile.py`) — scheduled daily at
   6:30 PM IST via GitHub Actions. Reads unprocessed rows from "Raw Intake",
   extracts lead facts, matches them against "Theos leads by month", and
   either reports a dry run or writes updates.

**Current mode: dry run only.** The reconciliation job will not write to
the tracker and Zoho writes are disabled until you flip `DRY_RUN=false` and
`ENABLE_ZOHO_WRITE=true` in the GitHub Actions secrets/variables yourself.

## Things only you can set up (accounts/credentials)

### 1. WhatsApp Cloud API (Meta)
- Go to developers.facebook.com → create a Meta App → add the
  "WhatsApp" product.
- You need the two "approved" lead chats to be reachable through a
  WhatsApp Business phone number registered to that app — a personal
  WhatsApp Web session does **not** carry over to the Cloud API. If the
  "Theos" and "Javeed Sir Theos lead" chats are currently in your personal
  WhatsApp / WhatsApp Business app, you'll need those same contacts
  messaging the Cloud-API-registered business number, or to use the
  Business app's own API opt-in if you're on WhatsApp Business.
- From the app, collect: `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`,
  and set a `WHATSAPP_VERIFY_TOKEN` (any string you choose) for webhook
  verification.

### 2. Google Sheets access
- Create a Google Cloud service account, enable the Sheets API, download
  its JSON key.
- Share the "Theos interiors sales tracker" spreadsheet with the service
  account's email (Editor access).
- Put the spreadsheet ID in `SHEET_ID` and the JSON key (base64-encoded)
  in `GOOGLE_SERVICE_ACCOUNT_JSON_B64`.

### 3. Anthropic API key (for lead extraction from message text)
- `ANTHROPIC_API_KEY` from console.anthropic.com.

### 4. Zoho CRM (held off for now per JOY's note — set up only when you
   confirm you want Zoho writes live)
- Self-client OAuth app in the Zoho API console, collect
  `ZOHO_CLIENT_ID`, `ZOHO_CLIENT_SECRET`, `ZOHO_REFRESH_TOKEN`.

### 5. Deploy the webhook
- Pick a host (Render.com has a free tier that's easy for this). Point
  it at `src/whatsapp_webhook.py` (`uvicorn src.whatsapp_webhook:app`).
- Register the deployed URL + `WHATSAPP_VERIFY_TOKEN` in the Meta app's
  webhook settings, subscribed to the `messages` field.

### 6. GitHub Actions secrets
Add all of the above as repo secrets (Settings → Secrets and variables →
Actions) so `.github/workflows/nightly-reconcile.yml` can use them.

## What I (Claude) cannot do for you
I can't create the Meta developer app, verify a WhatsApp Business number,
create the Google service account, or create the Zoho OAuth app — these
all require your own account logins and identity verification. Once you've
done those and added the secrets, tell me and I'll do a dry run.
