# Windows edition

Runs the exact same application as the Docker edition, locally on your
PC. `Shelfwright.pyw` starts the web server on `127.0.0.1:8765`
(nothing exposed to your network) and opens it in your browser.

## Setup

1. Install Python 3.10+ from [python.org](https://www.python.org/downloads/)
   — tick **"Add Python to PATH"** during install.
2. Double-click `install-requirements.bat` (installs `flask`, `mutagen`,
   `waitress` — the only three packages needed).
3. Double-click `Shelfwright.pyw`.

*(Optional)* double-click `create-desktop-shortcut.bat` to get a
Desktop icon that launches the app.

A small status window appears and your browser opens automatically.
Close the status window to stop the server.

## Using it

- **Browse...** next to Source picks your messy library — any drive,
  including mapped network shares (`Z:\Audiobooks`) or UNC paths
  (`\\NAS\share\...`).
- **Browse...** next to Destination picks an output folder (must not be
  inside the source).
- **1. Scan** → review the table → **2. Copy Into New Structure**.

Every feature documented in [`../docs/CHANGELOG.md`](../docs/CHANGELOG.md)
and referenced from the main [`../README.md`](../README.md) works
identically here — output-structure choices, duplicate policies, skip,
bulk edit, filters, Stop, metadata sync, the works.

## Network libraries

Pointing Source at a mapped drive or UNC path organizes a NAS library
from Windows, but copying then travels over the network twice (read +
write). For a large library already living on a NAS, the Docker edition
running *on* the NAS is faster — the output is identical either way.

## Files in this folder

| File | Purpose |
|---|---|
| `Shelfwright.pyw` | double-click to run |
| `install-requirements.bat` | one-time package install |
| `create-desktop-shortcut.bat` | optional: puts a Shelfwright icon on your Desktop |
| `Shelfwright.ico` | the app icon (used by the status window and the shortcut) |
| `core.py`, `app.py`, `templates/` | the application (identical to the Docker edition's files) |
