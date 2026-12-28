# Releasing a new version

Releases are automatic. You only change the version and push.

## Every release, in four steps

1. **Bump the version** (updates both editions and the README badge):
   ```bash
   python tools/bump_version.py 1.13.1
   ```
   (GitHub Desktop: *Repository → Open in Command Prompt*, then run that line.)
   No Python on the command line? Edit `VERSION = "..."` near the top of **both**
   `docker/app.py` and `windows/app.py` — they must match.
2. **Describe the change.** Add a `## [1.13.1]` section at the top of `docs/CHANGELOG.md` (`## v1.13.1` also works).
   Optional: write nicer release notes in `docs/RELEASE_NOTES_v1.13.1.md` (if that file
   exists it becomes the release description; otherwise the changelog section is used).
3. **Commit and push to `main`** (GitHub Desktop: *Commit to main*, then *Push origin*).
4. **Wait ~5 minutes.** Check the **Actions** tab: *Release* and then *Publish Docker image*
   should turn green. Then look at **Releases** on the repo's front page.

## What happens automatically

| Step | Workflow | Result |
|---|---|---|
| Every push to `main` | **CI** | Compiles and smoke-tests on Python 3.10 and 3.12 |
| Version changed in `app.py` | **Release** | Checks both editions agree, runs the smoke test, builds `shelfwright-docker-vX.Y.Z.zip`, `shelfwright-windows-vX.Y.Z.zip`, `shelfwright-github-vX.Y.Z.zip`, creates release + tag `vX.Y.Z` |
| New tag `vX.Y.Z` | **Publish Docker image** | Pushes `ghcr.io/<you>/shelfwright:X.Y.Z` (and `X.Y`); `latest` is updated by the push to `main` |

If a release for that version already exists, the Release workflow does nothing — so
normal pushes that don't change the version never create duplicates.

Each zip's file name carries the version; the folder inside it is always just `shelfwright`.

## One-time settings

- **Actions enabled** (Settings → Actions → General → *Allow all actions*).
- **Workflow permissions**: Settings → Actions → General → *Workflow permissions* →
  **Read and write permissions** (the workflows also request what they need explicitly,
  but this setting must not block it).
- **Docker image visible**: after the first publish, open the package
  (repo → right sidebar *Packages* → shelfwright → *Package settings*) and set
  visibility to **Public** so a NAS can pull it without logging in.

## Doing it by hand (or re-running)

- *Actions → Release → Run workflow* builds the release for the version currently in
  `app.py` (skips if it already exists).
- To redo a broken release: delete the release **and** its tag (Releases → the release →
  *Delete*, then Code → Tags → delete `vX.Y.Z`), then run the workflow again.
- To pin a NAS to a version, use `image: ghcr.io/<you>/shelfwright:1.13.1`.

## Troubleshooting

- **A tag `vX.Y.Z` exists but there is no release** — GitHub Desktop can push a tag when you commit. That no longer blocks the workflow: only an existing *release* does. Run *Actions → Release → Run workflow*.
- **"Version mismatch"** — `docker/app.py` and `windows/app.py` have different `VERSION`s.
  Run `python tools/bump_version.py X.Y.Z`.
- **Release created but no versioned Docker image** — open *Actions → Publish Docker image*;
  if it never started, run it manually with *Run workflow* and choose the tag `vX.Y.Z`
  in the *Use workflow from* box.
- **403 creating the release** — fix *Workflow permissions* (see above).
