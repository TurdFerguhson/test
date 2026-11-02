"""Constants for the Residio integration."""
from datetime import timedelta

DOMAIN = "residio"
API_BASE = "https://api.honeywell.com"
OAUTH2_AUTHORIZE = f"{API_BASE}/oauth2/authorize"
OAUTH2_TOKEN = f"{API_BASE}/oauth2/token"
CONF_API_KEY = "api_key"
SCAN_INTERVAL = timedelta(minutes=3)  # cloud API is rate limited
