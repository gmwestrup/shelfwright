# Shelfwright v1.13.0

Shelfwright (formerly Library Organizer) scans a messy audiobook and ebook
collection, lets you review and fix everything in your browser, then copies it —
never moves it — into a clean `Author/Series/Title` library for Audiobookshelf
or Calibre, with synced metadata.

**New in this release**
- **Change the colors.** New *Colors* button in the header: 8 preset themes (including a
  dark *Midnight* and a *High contrast* theme) plus color pickers for the header,
  background, panels, text and accent. Remembered per browser; one click to reset.
- **Automatic releases.** Pushing a new version to `main` builds the download zips,
  creates this release and publishes the matching Docker image.

**Downloads**
- `shelfwright-docker-v1.13.0.zip` — Docker / NAS edition
- `shelfwright-windows-v1.13.0.zip` — Windows edition
- `shelfwright-github-v1.13.0.zip` — the whole repository

**Upgrading Docker:** pull the new image (`ghcr.io/gmwestrup/shelfwright:latest`) and
recreate the container, or replace `core.py`, `app.py` and `templates/index.html`
in your app folder and restart it.
