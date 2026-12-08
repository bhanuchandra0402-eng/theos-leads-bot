"""Thin wrapper around gspread. Every write targets specific cells/rows by
header name and row match — this file never does a wholesale tab rewrite,
so existing formulas and unrelated rows are preserved."""
import base64
import json
from datetime import datetime, timezone

import gspread
from google.oauth2.service_account import Credentials

from .config import settings

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


def _client():
    if not settings.google_service_account_json_b64:
        raise RuntimeError(
            "GOOGLE_SERVICE_ACCOUNT_JSON_B64 is not set — see SETUP.md step 2."
        )
    raw = base64.b64decode(settings.google_service_account_json_b64)
    info = json.loads(raw)
    creds = Credentials.from_service_account_info(info, scopes=SCOPES)
    return gspread.authorize(creds)


def _open_sheet():
    if not settings.sheet_id:
        raise RuntimeError("SHEET_ID is not set — see SETUP.md step 2.")
    return _client().open_by_key(settings.sheet_id)


def get_or_create_raw_intake_ws():
    sh = _open_sheet()
    try:
        return sh.worksheet(settings.raw_intake_tab)
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(
            title=settings.raw_intake_tab, rows=1000, cols=6
        )
        ws.update(
            "A1:F1",
            [["timestamp_utc", "source_chat", "sender_name", "wa_message_id",
              "message_text", "processed"]],
        )
        return ws


def append_raw_message(source_chat: str, sender_name: str, wa_message_id: str,
                        message_text: str):
    ws = get_or_create_raw_intake_ws()
    ws.append_row(
        [
            datetime.now(timezone.utc).isoformat(),
            source_chat,
            sender_name,
            wa_message_id,
            message_text,
            "no",
        ],
        value_input_option="RAW",
    )


def get_unprocessed_raw_messages():
    """Returns list of (row_number, dict) for rows where processed == 'no'."""
    ws = get_or_create_raw_intake_ws()
    records = ws.get_all_records()
    out = []
    for i, rec in enumerate(records, start=2):  # row 1 is header
        if str(rec.get("processed", "")).strip().lower() != "yes":
            out.append((i, rec))
    return out


def mark_raw_messages_processed(row_numbers: list[int]):
    ws = get_or_create_raw_intake_ws()
    for row in row_numbers:
        ws.update_cell(row, 6, "yes")  # column F = processed


def get_tracker_worksheet():
    sh = _open_sheet()
    return sh.worksheet(settings.tracker_tab)


def get_tracker_rows():
    """Returns (header_row_index, header->col_index map, list of row dicts
    with their actual sheet row number)."""
    ws = get_tracker_worksheet()
    all_values = ws.get_all_values()
    if not all_values:
        raise RuntimeError(f"Tracker tab '{settings.tracker_tab}' is empty.")
    header = all_values[0]
    col_index = {name: idx for idx, name in enumerate(header)}

    missing = [
        label for label in settings.tracker_columns.values()
        if label not in col_index
    ]
    if missing:
        raise RuntimeError(
            f"Tracker tab is missing expected column(s): {missing}. "
            "Update config.yaml's tracker_columns to match the real sheet."
        )

    rows = []
    for i, row in enumerate(all_values[1:], start=2):
        rows.append({"row_number": i, "cells": row})
    return col_index, rows


def update_tracker_cell(row_number: int, col_index_zero_based: int, value: str):
    ws = get_tracker_worksheet()
    ws.update_cell(row_number, col_index_zero_based + 1, value)


def append_tracker_row(values_by_header: dict):
    """Appends a new row, placing values only in known columns, leaving the
    rest blank so we never guess at an unfamiliar schema."""
    ws = get_tracker_worksheet()
    header = ws.row_values(1)
    new_row = ["" for _ in header]
    for header_label, value in values_by_header.items():
        if header_label in header:
            new_row[header.index(header_label)] = value
    ws.append_row(new_row, value_input_option="RAW")
