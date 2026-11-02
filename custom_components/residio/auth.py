"""Auth0 login / refresh for the Resideo consumer API (flow per sfcodes/ha-resideo, MIT)."""
from __future__ import annotations

import base64
import hashlib
import html
import json
import re
import secrets
from dataclasses import dataclass
from typing import Any
from urllib.parse import parse_qs, urlencode, urlparse

import aiohttp

from .const import *  # noqa: F403


class ResidioAuthError(Exception):
    """Credentials/token rejected. `code` is the Auth0 error code if known."""

    def __init__(self, msg: str, code: str | None = None) -> None:
        super().__init__(msg)
        self.code = code


class ResidioConnectionError(Exception):
    """Transport failure."""


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _pkce() -> tuple[str, str, str]:
    verifier = _b64url(secrets.token_bytes(32))
    challenge = _b64url(hashlib.sha256(verifier.encode()).digest())
    return verifier, challenge, _b64url(secrets.token_bytes(32))


def _authorize_params(state: str, challenge: str) -> dict[str, str]:
    return {
        "state": state, "scope": SCOPE, "signUpUrl": SIGN_UP_URL, "client_id": CLIENT_ID,
        "code_challenge_method": "S256", "response_type": "code", "max_age": "0",
        "audience": AUDIENCE, "redirect_uri": REDIRECT_URI, "code_challenge": challenge,
        "prompt": "login", "auth0Client": AUTH0_CLIENT_APP,
    }


def _auth0_error(body: str) -> str | None:
    try:
        p = json.loads(body)
    except ValueError:
        p = None
    code = None
    if isinstance(p, dict):
        code = p.get("code") or p.get("name") or p.get("error")
    if code in ("invalid_user_password", "invalid_grant", "invalid_credentials") or (
        code is None and ("Wrong email or password" in body or "invalid_grant" in body)
    ):
        return "invalid_credentials"
    return str(code) if code else None


@dataclass(frozen=True)
class AuthorizeRequest:
    url: str
    verifier: str
    state: str


def build_authorize_request() -> AuthorizeRequest:
    """URL the user opens in a browser (can solve a CAPTCHA) when headless login is blocked."""
    verifier, challenge, state = _pkce()
    return AuthorizeRequest(f"{AUTHORIZE_URL}?{urlencode(_authorize_params(state, challenge))}", verifier, state)


def parse_redirect(pasted: str, state: str) -> str:
    """Extract the auth `code` from the pasted `com.resideo.firstalert://...?code=..` URL."""
    pasted = pasted.strip()
    q = parse_qs(urlparse(pasted).query) if "?" in pasted else {}
    if not q:
        if not pasted or "=" in pasted:
            raise ResidioAuthError("No code found", "invalid_code")
        return pasted  # bare code
    if err := q.get("error", [None])[0]:
        raise ResidioAuthError(err, err)
    code = q.get("code", [None])[0]
    if not code:
        raise ResidioAuthError("No code found", "invalid_code")
    if (got := q.get("state", [None])[0]) and got != state:
        raise ResidioAuthError("State mismatch", "state_mismatch")
    return code


def jwt_claims(token: str | None) -> dict[str, Any]:
    try:
        part = token.split(".")[1]  # type: ignore[union-attr]
        return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
    except Exception:  # noqa: BLE001
        return {}


class ResidioAuth:
    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._s = session

    async def _token(self, payload: dict[str, Any], ua: str = WEB_UA) -> dict[str, Any]:
        try:
            async with self._s.post(
                TOKEN_URL, json=payload,
                headers={"Content-Type": "application/json", "User-Agent": ua, "Auth0-Client": AUTH0_CLIENT_APP},
            ) as r:
                text = await r.text()
                if r.status != 200:
                    code = _auth0_error(text)
                    if r.status in (400, 401, 403):
                        raise ResidioAuthError(f"token endpoint {r.status}", code)
                    raise ResidioConnectionError(f"token endpoint {r.status}: {text[:200]}")
                return json.loads(text)
        except (aiohttp.ClientError, TimeoutError) as err:
            raise ResidioConnectionError(str(err)) from err

    async def exchange_code(self, code: str, verifier: str) -> dict[str, Any]:
        return await self._token({
            "client_id": CLIENT_ID, "code": code, "redirect_uri": REDIRECT_URI,
            "code_verifier": verifier, "grant_type": "authorization_code",
        })

    async def refresh(self, refresh_token: str) -> dict[str, Any]:
        return await self._token({"grant_type": "refresh_token", "refresh_token": refresh_token, "client_id": CLIENT_ID})

    async def login(self, email: str, password: str) -> dict[str, Any]:
        """Headless Auth0 classic login. May raise ResidioAuthError(code='invalid_captcha')."""
        verifier, challenge, state = _pkce()
        try:
            async with aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(), headers={"User-Agent": WEB_UA}) as s:
                async with s.get(AUTHORIZE_URL, params=_authorize_params(state, challenge), allow_redirects=False) as r:
                    if r.status != 302:
                        raise ResidioAuthError(f"authorize returned {r.status}", "unexpected")
                    a0_state = parse_qs(urlparse(r.headers.get("Location", "")).query).get("state", [None])[0]
                if not a0_state:
                    raise ResidioAuthError("no state", "unexpected")
                async with s.get(LOGIN_PAGE_URL, params={"state": a0_state}) as r:
                    if r.status != 200:
                        raise ResidioAuthError(f"login page {r.status}", "unexpected")
                csrf = next((c.value for c in s.cookie_jar if c.key == "_csrf"), None)
                if not csrf:
                    raise ResidioAuthError("no csrf cookie", "unexpected")
                async with s.post(
                    LOGIN_URL,
                    json={
                        "client_id": CLIENT_ID, "redirect_uri": REDIRECT_URI, "tenant": TENANT,
                        "response_type": "code", "scope": SCOPE, "audience": AUDIENCE, "_csrf": csrf,
                        "state": a0_state, "_intstate": "deprecated", "username": email,
                        "password": password, "connection": CONNECTION,
                    },
                    headers={"Auth0-Client": AUTH0_CLIENT_BROWSER, "Origin": AUTH0_BASE},
                ) as r:
                    status, body = r.status, await r.text()
                code = _auth0_error(body)
                m = re.search(r'name="wresult"\s+value="([^"]+)"', body)
                if status != 200 or code == "invalid_credentials" or not m:
                    raise ResidioAuthError(f"login failed ({status})", code or "unexpected")
                form = {"wa": "wsignin1.0", "wresult": html.unescape(m.group(1))}
                if mc := re.search(r'name="wctx"\s+value="([^"]+)"', body):
                    form["wctx"] = html.unescape(mc.group(1))
                async with s.post(CALLBACK_URL, data=form, headers={"Origin": AUTH0_BASE}, allow_redirects=False) as r:
                    resume = r.headers.get("Location", "")
                    if r.status != 302 or not resume:
                        raise ResidioAuthError(f"callback {r.status}", "unexpected")
                if not resume.startswith("http"):
                    resume = AUTH0_BASE + resume
                async with s.get(resume, allow_redirects=False) as r:
                    q = parse_qs(urlparse(r.headers.get("Location", "")).query)
                auth_code = q.get("code", [None])[0]
                if not auth_code or q.get("state", [None])[0] != state:
                    raise ResidioAuthError("no authorization code", q.get("error", ["unexpected"])[0])
        except (aiohttp.ClientError, TimeoutError) as err:
            raise ResidioConnectionError(str(err)) from err
        return await self.exchange_code(auth_code, verifier)
