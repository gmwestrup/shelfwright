<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/brand/logo-horizontal-dark.svg">
    <img src="docs/brand/logo-horizontal.svg" alt="Shelfwright" width="560">
  </picture>
</p>

# Shelfwright

<p align="center">
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-C2913A">
  <img alt="Python 3.9+" src="https://img.shields.io/badge/python-3.9%2B-1B2733">
  <img alt="Docker ready" src="https://img.shields.io/badge/docker-ready-1B2733">
  <img alt="Windows" src="https://img.shields.io/badge/windows-supported-1B2733">
  <img alt="Version 1.13.0" src="https://img.shields.io/badge/version-1.13.0-C2913A">
</p>

> *Formerly “Library Organizer.”* Same app — new name, new icon.

Scans a messy audiobook & ebook collection, lets you review and fix every
title in a browser, then **copies** (never moves) everything into a clean

```
Author/
  Series/
    Title/
      ...files...
```

structure — ready for [Audiobookshelf](https://www.audiobookshelf.org/) or
[Calibre](https://calibre-ebook.com/) to import cleanly.

This is not a library manager. It does one job — build a perfect folder
structure with correct, synced metadata — and then gets out of the way.

![Before: a messy Downloads folder full of inconsistent names. After: a clean Author/Series/Title library with metadata embedded.](docs/images/before-after.svg)

## Why

Ripped and downloaded collections accumulate a decade of inconsistent
naming: `THE MARTIAN by andy weir.m4b`, `New folder (3)`, `wise mans fear
book2.m4b`, box sets whose sidecar metadata all says the same generic
title. Audiobookshelf and Calibre can only be as good as the folders you
feed them. Shelfwright reads every clue a book actually carries —
embedded tags, sidecar `.opf`/`metadata.json` files, folder structure,
filenames, and (optionally) online lookups — reconciles them, lets you
review anything uncertain, and produces a library your media server
imports correctly the first time.

## Two editions, one engine

| | Windows | Docker / NAS |
|---|---|---|
| Where it runs | your PC | your NAS, next to the files |
| Interface | opens in your browser (`127.0.0.1:8765`) | opens in your browser (`NAS-IP:8765`) |
| Setup | Python + one `.bat` | `docker compose up -d` |
| Best for | libraries on your PC or an attached drive | large libraries already living on a NAS — copying happens at full disk speed, no network round-trip |

Both editions run the **exact same application code** (`core.py` +
`app.py` + `templates/`) — a fix in one is a fix in both, by construction.
See [`docker/`](docker/) and [`windows/`](windows/) for each edition's
files, and [`docs/INSTALL.md`](docs/INSTALL.md) for full setup
instructions, NAS path gotchas, and a troubleshooting table built from
real deployment issues.

## What it does

### Screenshots

**1. Scan and review.** Everything it found, color-coded. Orange rows need a
human look, purple rows are possible duplicates, and the *Meta* column shows
where each answer came from (`tags`, `folders`, `filename`).

![Shelfwright review screen after a scan: 14 books found, two orange rows needing review, two purple possible duplicates.](docs/images/review-screen.png)

**2. Copy.** Pick a duplicate policy, click Copy, and the clean library is
built next to your originals. Green = copied, grey = skipped (here the older
duplicate was skipped by the *keep newest* policy).

![Shelfwright after copying: 13 books copied into Author/Series/Title folders, one duplicate skipped.](docs/images/after-copy.png)

*Screenshots use a small demo library of public-domain titles. Nothing in the
table is final until you click Copy.*

**What the result looks like** (from that same demo run):

```
Arthur Conan Doyle/
  Sherlock Holmes/
    A Study in Scarlet/      01 - Chapter 01.mp3 ... metadata.opf  metadata.json
    The Sign of the Four/    The Sign of the Four.m4b  metadata.opf  metadata.json
H. G. Wells/
  The Invisible Man/
  The Time Machine/
  The War of the Worlds/
Jane Austen/
  Pride and Prejudice/       Disc 1 - 01.mp3 ... Disc 2 - 03.mp3
Jules Verne/
  Around the World in 80 Days/
  Journey to the Center of the Earth/
  Twenty Thousand Leagues Under the Sea/
Mary Shelley/
  Frankenstein/
Unknown Author/              <- the rows that were marked "needs review"
```

**Detection**, in order of trust (each source fills in only what the
previous one couldn't):
1. Sidecar metadata (`metadata.opf`, `metadata.json`) — deliberately
   curated data wins over everything else
2. Embedded tags (ID3 / MP4 atoms / Vorbis comments / EPUB OPF)
3. Folder structure (`Author/Series/Book`, disc/part subfolders, box-set
   ranges)
4. Filename parsing (`Author - Series 01 - Title`, numbered prefixes,
   roman-numeral parts, disc/CD/part markers)
5. Optional online lookup (Audible catalog for series data, Google Books,
   Open Library)

Any source can be individually demoted to "last resort" per-scan (opf /
metadata.json / embedded tags), for libraries where one of those was
polluted by a bad import.

**Review**, built for libraries of any size:
- Color-coded table (ready / needs review / copied / duplicate / skipped /
  error), searchable and filterable, with adjustable rows-per-page
- Edit any cell in place; bulk-edit a multi-page selection at once
- Duplicate detection with resolution policies (keep newest / oldest /
  largest / best format / fewest files / keep all with numbered folders)
- Five output layouts (nested by series, flat, title-only, ...), previewed
  live before anything is copied
- A folder picker to scan just one subfolder instead of the whole library
- Stop button for any running scan, lookup, or copy — always safe to
  resume

**Safety**:
- Copy-never-move; the Docker edition mounts the source **read-only**
- Every copied file is size-verified against the original
- A disk-space check runs before any copy that can't finish
- The review plan auto-saves and survives a restart
- A collision guard stops two books from silently merging into one folder

**Metadata sync**: the reviewed data is the source of truth and gets
written back everywhere in the *copy* — `metadata.opf`, an
Audiobookshelf-style `metadata.json`, and the embedded tags of the copied
audio/epub files (originals are never touched).

See [`docs/CHANGELOG.md`](docs/CHANGELOG.md) for the full version history.

### Make it yours

The **🎨 Colors** button in the header switches between 8 built-in themes (including a
dark *Midnight* and a *High contrast* theme) or lets you pick your own header, background,
panel, text and accent colors. It's remembered in your browser; *Reset to default* undoes it.

## Quick start

**Windows** — see [`windows/README.md`](windows/README.md)
```
windows\install-requirements.bat
windows\Shelfwright.pyw
```

**Docker / NAS** — see [`docs/INSTALL.md`](docs/INSTALL.md)
```
cd docker
# edit the three volume paths in docker-compose.yml
docker compose up -d
```
Then open `http://<host>:8765`.

## Run from source

```
pip install -r requirements.txt
cd docker          # or windows - the app files are identical
python app.py      # then open http://127.0.0.1:8765
```
Set `SOURCE_DIR` and `DEST_DIR` (or just type the paths into the page). Run
the checks with `python tests/test_smoke.py`.

## Known limitations

Honest list of things the scanner does not (yet) get right — useful to know,
and the best places to contribute a test case:

- **Bare `Author/Title.m4b` layouts with no embedded tags.** If an author
  folder holds a single loose file (or several separate `.m4b` files side by
  side), the folder can be mistaken for the book, so the author ends up
  *Unknown* or the files are grouped as one book. Embedded tags or an `.opf`
  sidecar avoid this, and anything it is unsure about is marked *needs review*.
- **Filename order.** `Title - Author.epub` is ambiguous with
  `Author - Title.epub`; Shelfwright assumes the second unless a tag or
  folder says otherwise.
- **Copy-style suffixes.** `Book (1).epub` and `Book - Copy.epub` are not
  recognized as duplicates of `Book.epub` unless the title metadata matches.
- **No login on the web UI.** Keep it on your home network; never port-forward it
  (see [SECURITY.md](SECURITY.md)).

## License

MIT — see [LICENSE](LICENSE). Note: the audio-tag reading/writing uses
[mutagen](https://github.com/quodlibet/mutagen) (GPL-2.0), installed as a
separate dependency rather than bundled; see the license file for what
that means for redistribution.

## Contributing

Issues and pull requests welcome — screenshots of real (anonymized)
folder/file naming patterns the parser gets wrong are the single most
useful kind of bug report for this project. See
[`CONTRIBUTING.md`](CONTRIBUTING.md).
