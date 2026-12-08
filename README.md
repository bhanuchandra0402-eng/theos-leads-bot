# theos-leads-bot

Reads the two approved Theos WhatsApp lead chats and reconciles new/changed
leads into the "Theos leads by month" Google Sheet tab, daily at 6:30 PM IST.

**Scope (agreed with the JOY desktop companion, 2026-12-08):** this bot
owns WhatsApp intake and is the only automated writer to the tracker sheet.
JOY (running on Bhanu's Windows PC) reads the tracker and owns desktop
reminders — it does not write to the sheet.

**Current status: scaffolded, not yet live.**
- [x] Webhook receiver for WhatsApp Cloud API messages → raw intake sheet
- [x] Lead extraction (Claude) from raw message text
- [x] Reconciliation logic — dry-run by default, writes specific cells only
- [x] Nightly GitHub Action (6:30 PM IST)
- [ ] Zoho CRM writes — intentionally unimplemented until scope is confirmed
- [ ] Webhook deployed anywhere / WhatsApp Cloud API app actually connected
- [ ] Real Google Sheets credentials wired in
- [ ] First dry run reviewed

See **SETUP.md** for exactly what accounts/credentials need to be created
(these require your own logins — Claude/this bot can't create them for you)
before anything here can actually run.

## Layout
- `src/whatsapp_webhook.py` — FastAPI app, deploy as an always-on service
- `src/reconcile.py` — the daily job, run by GitHub Actions
- `src/lead_extractor.py` — Claude-based message → structured facts
- `src/sheets_client.py` — all Google Sheets reads/writes (cell-level, never
  a wholesale tab rewrite)
- `src/zoho_client.py` — stub, refuses to write until `ENABLE_ZOHO_WRITE=true`
  and Zoho creds are present
- `config.example.yaml` — tab names, column mapping, approved source chats
- `.github/workflows/nightly-reconcile.yml` — the 6:30 PM IST schedule
