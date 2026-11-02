"""Constants for the Residio integration.

Endpoints, client id and API key are those of the Resideo / First Alert mobile app (public
Auth0 client), as documented in https://github.com/sfcodes/ha-resideo (MIT, see NOTICE).
No developer.honeywellhome.com account is needed.
"""
from datetime import timedelta

DOMAIN = "residio"
CONF_REFRESH_TOKEN = "refresh_token"
SCAN_INTERVAL = timedelta(minutes=2)

AUTH0_BASE = "https://login.resideo.com"
AUTHORIZE_URL = f"{AUTH0_BASE}/authorize"
LOGIN_PAGE_URL = f"{AUTH0_BASE}/login"
LOGIN_URL = f"{AUTH0_BASE}/usernamepassword/login"
CALLBACK_URL = f"{AUTH0_BASE}/login/callback"
TOKEN_URL = f"{AUTH0_BASE}/oauth/token"

CLIENT_ID = "SRmiA7CaYi1JgivDZdzzoZu4X5VBogGt"
REDIRECT_URI = "com.resideo.firstalert://login.resideo.com/ios/com.resideo.firstalert/callback"
AUDIENCE = "https://resideo-prod.auth0.com/api/v2/"
SCOPE = "openid profile email offline_access"
TENANT = "resideo-prod"
CONNECTION = "Username-Password-Authentication"
SIGN_UP_URL = "https://myid.resideo.com/sign-up?userType=consumer"
AUTH0_CLIENT_APP = (
    "eyJ2ZXJzaW9uIjoiMS4xNC4wIiwibmFtZSI6ImF1dGgwLWZsdXR0ZXIiLCJlbnYiOnsiY29yZSI6"
    "IjIuMTAuMCIsImlPUyI6IjI2LjEiLCJzd2lmdCI6IjUueCJ9fQ"
)
AUTH0_CLIENT_BROWSER = "eyJuYW1lIjoiYXV0aDAuanMtdWxwIiwidmVyc2lvbiI6IjkuMTMuMiJ9"
WEB_UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"
APP_UA = "First Alert/2440 CFNetwork/3860.600.12 Darwin/25.5.0"

API_BASE = "https://api.ha.resideo.com"
APIM_KEY = "b60885e8a9b44680a29ea1f03452878a"
ACCOUNTS_PATH = "/ris-public-api/api/v1/accounts"
THERMOSTAT_V2 = "/ris-public-api/api/v2/devices/thermostats/{mac}"  # reads
THERMOSTAT_V1 = "/ris-public-api/api/v1/devices/thermostats/{mac}"  # commands
CHANNEL_ID = "ds-notification-service"
TOKEN_MARGIN = 300  # refresh when <5 min left
