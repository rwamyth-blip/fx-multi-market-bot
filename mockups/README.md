# Mockups

## MT5 Connection / Credentials

Open [`mt5_credentials.html`](mt5_credentials.html) in a browser.

This is a **static UI mockup** only:

- It does not connect to MetaTrader 5 or send credentials anywhere.
- All values are **example data** (`YourBroker-Demo`, `12345678`, `Demo@1234`).
- It mirrors the fields and checks in `mt5_credentials.py`:
  - credential source (`mt5.env`, `mt5_config.json`, environment)
  - broker server / login / password
  - terminal executable path
  - connection test and status
  - terminal / IPC / account checks

Use it as a visual reference for a future dashboard settings page.
