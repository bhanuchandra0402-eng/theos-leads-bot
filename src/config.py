"""Loads config.yaml plus env-var overrides (env vars win)."""
import os
import yaml
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_yaml():
    path = REPO_ROOT / "config.yaml"
    if not path.exists():
        path = REPO_ROOT / "config.example.yaml"
    with open(path) as f:
        return yaml.safe_load(f)


_cfg = _load_yaml()


def env_bool(name: str, default: bool) -> bool:
    val = os.environ.get(name)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


class Settings:
    # WhatsApp
    whatsapp_access_token = os.environ.get("WHATSAPP_ACCESS_TOKEN", "")
    whatsapp_phone_number_id = os.environ.get("WHATSAPP_PHONE_NUMBER_ID", "")
    whatsapp_verify_token = os.environ.get("WHATSAPP_VERIFY_TOKEN", "")

    # Sheets
    sheet_id = os.environ.get("SHEET_ID", "")
    google_service_account_json_b64 = os.environ.get(
        "GOOGLE_SERVICE_ACCOUNT_JSON_B64", ""
    )
    raw_intake_tab = _cfg["sheet"]["raw_intake_tab"]
    tracker_tab = _cfg["sheet"]["tracker_tab"]
    tracker_columns = _cfg["sheet"]["tracker_columns"]

    # Anthropic
    anthropic_api_key = os.environ.get("ANTHROPIC_API_KEY", "")

    # Zoho
    zoho_client_id = os.environ.get("ZOHO_CLIENT_ID", "")
    zoho_client_secret = os.environ.get("ZOHO_CLIENT_SECRET", "")
    zoho_refresh_token = os.environ.get("ZOHO_REFRESH_TOKEN", "")

    # Behaviour
    approved_source_chats = _cfg["approved_source_chats"]
    dry_run = env_bool("DRY_RUN", _cfg["reconciliation"]["dry_run_default"])
    enable_zoho_write = env_bool(
        "ENABLE_ZOHO_WRITE", _cfg["zoho"]["enabled_default"]
    )


settings = Settings()
