# Shelfwright v1.12.3

Shelfwright (formerly Library Organizer) scans a messy audiobook and ebook
collection, lets you review and fix everything in your browser, then copies it —
never moves it — into a clean `Author/Series/Title` library for Audiobookshelf
or Calibre, with synced metadata.

**New in this release**
- Published Docker image on GHCR (`ghcr.io/<owner>/shelfwright`) via GitHub Actions, and a one-image Portainer stack.
- Portainer stack that loads Shelfwright straight from GitHub (`docker/portainer-stack-from-github.yml`).
- Fix: the review table now always refreshes after a quick scan or copy.
- Real screenshots and an example output tree in the README.
- Repo extras: `requirements.txt`, `SECURITY.md`, issue and PR templates.

**Downloads** (attach these to the release)
- `shelfwright-docker-v1.12.3.zip` — Docker / NAS edition
- `shelfwright-windows-v1.12.3.zip` — Windows edition

**Upgrading Docker:** replace `core.py`, `app.py` and `templates/index.html`
in your app folder and restart the container.

Full history: `docs/CHANGELOG.md`.
