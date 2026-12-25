## What this changes

## Checklist
- [ ] `python tests/test_smoke.py` passes
- [ ] If I touched `core.py`, `app.py` or `templates/index.html`, I made the same change in BOTH `docker/` and `windows/` (the test checks they are identical)
- [ ] Parser fix? I added a case to `tests/test_smoke.py` for the layout that was wrong
- [ ] No personal paths, IPs or usernames in the diff
