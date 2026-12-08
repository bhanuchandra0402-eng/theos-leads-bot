"""WhatsApp Cloud API webhook receiver. Deploy this as an always-on service
(see SETUP.md step 5). It does the minimum possible: verify the webhook,
accept inbound messages from the two approved chats only, and append them
to the 'Raw Intake' Sheets tab. All lead extraction and sheet reconciliation
happens later in reconcile.py, not here — this endpoint must stay fast and
simple since Meta expects a quick 200 response.
"""
import logging

from fastapi import FastAPI, Request, Response

from .config import settings
from .sheets_client import append_raw_message

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("whatsapp_webhook")

app = FastAPI()


@app.get("/webhook")
def verify(request: Request):
    """Meta's webhook verification handshake."""
    mode = request.query_params.get("hub.mode")
    token = request.query_params.get("hub.verify_token")
    challenge = request.query_params.get("hub.challenge")
    if mode == "subscribe" and token == settings.whatsapp_verify_token:
        return Response(content=challenge, media_type="text/plain")
    return Response(status_code=403)


@app.post("/webhook")
async def receive(request: Request):
    payload = await request.json()
    try:
        entries = payload.get("entry", [])
        for entry in entries:
            for change in entry.get("changes", []):
                value = change.get("value", {})
                contacts = {
                    c["wa_id"]: c.get("profile", {}).get("name", "")
                    for c in value.get("contacts", [])
                }
                for msg in value.get("messages", []):
                    _handle_message(msg, contacts)
    except Exception:
        log.exception("Failed to process webhook payload")
        # Still return 200 — Meta retries aggressively on non-2xx and we
        # don't want a transient Sheets hiccup to trigger a retry storm.
    return Response(status_code=200)


def _handle_message(msg: dict, contacts: dict):
    wa_id = msg.get("from", "")
    sender_name = contacts.get(wa_id, wa_id)

    # Only the two approved chats are lead sources. Everything else is
    # dropped here, not stored — this bot must never ingest arbitrary chats.
    if sender_name not in settings.approved_source_chats:
        log.info("Dropping message from non-approved chat: %s", sender_name)
        return

    text = ""
    if msg.get("type") == "text":
        text = msg.get("text", {}).get("body", "")
    else:
        text = f"[unsupported message type: {msg.get('type')}]"

    append_raw_message(
        source_chat=sender_name,
        sender_name=sender_name,
        wa_message_id=msg.get("id", ""),
        message_text=text,
    )
    log.info("Stored message from %s (id=%s)", sender_name, msg.get("id"))
