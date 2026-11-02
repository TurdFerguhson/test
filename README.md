# Residio Thermostat – Home Assistant custom integration

Cloud-polling integration for Resideo / Honeywell Home / First Alert thermostats. Signs in with
your **Resideo app email and password** (no developer.honeywellhome.com account needed) using the
same private API as the mobile app.

## Features
`climate` entity: mode (off/heat/cool/auto), heat/cool setpoints or range, fan (auto/on/circulate),
current temperature/humidity, running action. Plus outdoor humidity sensor. Polls every 2 minutes
(`SCAN_INTERVAL` in `const.py`).

## Install
Copy `custom_components/residio` into your HA config directory (or add this repo to HACS as a custom
repository) and restart. Add Integration → **Residio Thermostat**.

If Resideo demands a CAPTCHA, the flow falls back to browser sign-in: open the URL, sign in, paste
the final `com.resideo.firstalert://...` address back.

## Caveats
- Uses an unofficial, reverse-engineered API; Resideo can change or block it. Check their terms.
- Untested on real hardware by the author; derived from https://github.com/sfcodes/ha-resideo
  (MIT, see `NOTICE`), which is far more complete (live push updates, room sensors, holds, air quality).
  Use it directly if you want the full feature set.
- Credential-free alternative: if your thermostat has a HomeKit/Matter code, use HA's built-in HomeKit
  Device / Matter integration instead.
