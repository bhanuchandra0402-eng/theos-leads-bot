"""Daily reconciliation job. Scheduled for 6:30 PM IST via GitHub Actions
(.github/workflows/nightly-reconcile.yml).

Flow:
  1. Pull unprocessed rows from 'Raw Intake' (written by whatsapp_webhook.py).
  2. Run each through lead_extractor to get structured facts.
  3. Match against the existing tracker by name (simple, conservative —
     exact or near-exact name match only; anything else is skipped, never
     guessed).
  4. In DRY_RUN mode (default): report what would change, write nothing.
  5. Otherwise: append new rows / update matched rows in specific cells
     only (never rewrite the sheet), mark raw rows processed, and (if
     ENABLE_ZOHO_WRITE) call zoho_client.
  6. Print a summary — this is what you read in the GitHub Actions log.
"""
import logging
import sys
from difflib import SequenceMatcher

from .config import settings
from .lead_extractor import extract_lead_facts
from .sheets_client import (
    append_tracker_row,
    get_tracker_rows,
    get_unprocessed_raw_messages,
    mark_raw_messages_processed,
    update_tracker_cell,
)
from .zoho_client import upsert_lead

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
log = logging.getLogger("reconcile")

NAME_MATCH_THRESHOLD = 0.85


def _name_matches(a: str, b: str) -> bool:
    if not a or not b:
        return False
    return SequenceMatcher(None, a.lower().strip(), b.lower().strip()).ratio() >= NAME_MATCH_THRESHOLD


def run():
    mode = "DRY RUN (no writes)" if settings.dry_run else "LIVE (writing to sheet)"
    log.info("Starting reconciliation — mode: %s", mode)

    raw_messages = get_unprocessed_raw_messages()
    log.info("Found %d unprocessed raw message(s)", len(raw_messages))

    if not raw_messages:
        log.info("Nothing to do.")
        return

    col_index, tracker_rows = get_tracker_rows()
    name_col = settings.tracker_columns["name"]
    date_col = settings.tracker_columns["date"]
    status_col = settings.tracker_columns["status"]
    notes_col = settings.tracker_columns["notes"]

    added, updated, skipped, blocked = [], [], [], []
    processed_row_numbers = []

    for row_number, rec in raw_messages:
        source_chat = rec.get("source_chat", "")
        message_text = rec.get("message_text", "")

        if source_chat not in settings.approved_source_chats:
            blocked.append((row_number, "source chat not in approved list"))
            continue

        try:
            facts = extract_lead_facts(message_text)
        except Exception as e:
            blocked.append((row_number, f"extraction failed: {e}"))
            continue

        processed_row_numbers.append(row_number)

        if facts.get("needs_review"):
            skipped.append((row_number, facts.get("reasoning", "needs_review")))
            continue

        if not facts.get("is_new_lead"):
            skipped.append((row_number, "not identified as a new/changed lead"))
            continue

        client_name = facts.get("client_name")
        if not client_name:
            skipped.append((row_number, "no client name extracted"))
            continue

        # Look for an existing matching row.
        match = None
        for tr in tracker_rows:
            existing_name = tr["cells"][col_index[name_col]] if col_index[name_col] < len(tr["cells"]) else ""
            if _name_matches(existing_name, client_name):
                match = tr
                break

        planned = {
            "name": client_name,
            "source": source_chat,
            "commitment": facts.get("confirmed_commitment"),
            "commitment_date": facts.get("commitment_date"),
            "commitment_time": facts.get("commitment_time"),
            "commitment_place": facts.get("commitment_place"),
        }

        if match:
            updated.append((row_number, match["row_number"], planned))
            if not settings.dry_run:
                note = ""
                if facts.get("confirmed_commitment"):
                    note = (
                        f"Confirmed: {facts.get('commitment_date')} "
                        f"{facts.get('commitment_time')} at "
                        f"{facts.get('commitment_place')}"
                    )
                    update_tracker_cell(match["row_number"], col_index[status_col], "Commitment confirmed")
                    if notes_col in col_index:
                        update_tracker_cell(match["row_number"], col_index[notes_col], note)
        else:
            added.append((row_number, planned))
            if not settings.dry_run:
                append_tracker_row({
                    name_col: client_name,
                    settings.tracker_columns["source_chat"]: source_chat,
                    status_col: "New lead",
                })

        if not settings.dry_run and settings.enable_zoho_write:
            upsert_lead(client_name=client_name, phone="", status="New/updated lead")

    if not settings.dry_run and processed_row_numbers:
        mark_raw_messages_processed(processed_row_numbers)

    log.info("=" * 60)
    log.info("SUMMARY (%s)", mode)
    log.info("  New rows %s: %d", "that would be added" if settings.dry_run else "added", len(added))
    log.info("  Rows %s: %d", "that would be updated" if settings.dry_run else "updated", len(updated))
    log.info("  Skipped (uncertain/not a lead): %d", len(skipped))
    log.info("  Blocked (errors/unapproved source): %d", len(blocked))
    for row_number, reason in skipped:
        log.info("    skipped raw row %d: %s", row_number, reason)
    for row_number, reason in blocked:
        log.info("    blocked raw row %d: %s", row_number, reason)
    log.info("=" * 60)


if __name__ == "__main__":
    try:
        run()
    except Exception:
        log.exception("Reconciliation failed")
        sys.exit(1)
