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

The default source in the page is **`mt5_config.json`** (local login). The real
file is gitignored. The repository ships [`../mt5_config.example.json`](../mt5_config.example.json)
with the same example credentials shown in the page.

Use it as a visual reference / local-login UI mockup for a future dashboard
settings page.
