# Residio Thermostat – Home Assistant custom integration

Cloud-polling integration for Resideo / Honeywell Home ("Residio") thermostats using the
official Honeywell Home v2 API. Provides a `climate` entity (mode, heat/cool/range setpoints,
current temp/humidity, running action) and outdoor temperature/humidity sensors.

## Prerequisites
1. Create an app at <https://developer.honeywellhome.com> (approval can take a while).
2. Set its callback URL to `https://my.home-assistant.io/redirect/oauth`.
3. Note the **Consumer Key** and **Consumer Secret**.

## Install
Copy `custom_components/residio` into your HA config directory (or add this repo to HACS as a custom repository), restart HA.

## Setup
1. Settings → Devices & services → Application credentials → add **Residio Thermostat** with the Consumer Key (client ID) and Consumer Secret.
2. Add Integration → **Residio Thermostat**, enter the Consumer Key again (sent as `apikey`), then sign in with your Resideo account.

Polls every 3 minutes (API is rate limited). Edit `SCAN_INTERVAL` in `const.py` to change.

## Notes
Untested against live hardware; written to the documented v2 API. Field names/units follow that spec.
