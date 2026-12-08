"""Zoho CRM writes — disabled by default (ENABLE_ZOHO_WRITE=false).
Per the JOY coordination note (2026-12-08): Zoho writes stay off until
Bhanu separately confirms that scope. This module is a stub so the
reconcile job can call it unconditionally without branching everywhere,
but it refuses to do anything until explicitly enabled."""
import logging

from .config import settings

log = logging.getLogger("zoho_client")


def upsert_lead(client_name: str, phone: str, status: str) -> dict:
    if not settings.enable_zoho_write:
        log.info(
            "Zoho write skipped (ENABLE_ZOHO_WRITE=false): would upsert %s",
            client_name,
        )
        return {"skipped": True, "reason": "ENABLE_ZOHO_WRITE is false"}

    if not (settings.zoho_client_id and settings.zoho_client_secret
            and settings.zoho_refresh_token):
        raise RuntimeError(
            "ENABLE_ZOHO_WRITE is true but Zoho credentials are missing — "
            "see SETUP.md step 4."
        )

    # Real Zoho CRM API call goes here once credentials + scope are
    # confirmed. Left unimplemented on purpose until that happens, so a
    # misconfigured flag can't silently write partial/wrong data.
    raise NotImplementedError(
        "Zoho write path is not implemented yet — build this once Bhanu "
        "confirms the Zoho scope (which module/fields to write)."
    )
