# Security

## Important: the web UI has no login

Shelfwright's browser interface has **no authentication**. Anyone who can reach
its port can read your folder listings and start a copy. So:

- Run it on your own PC or home network only.
- **Never port-forward it** or expose it to the internet. If you need remote
  access, put it behind a VPN or an authenticating reverse proxy.
- The Windows edition binds to `127.0.0.1` (this PC only). The Docker edition
  binds to all interfaces inside the container so your LAN can reach it.

## Safety design

- Originals are never modified: it copies, never moves. The Docker compose files
  mount the source folder **read-only** (`:ro`).
- Copies are size-verified, and a disk-space check runs first.

## Reporting a vulnerability

Please use GitHub's private reporting: **Security → Report a vulnerability** on
this repository. Include what you found and how to reproduce it. Please don't
open a public issue for security problems.
