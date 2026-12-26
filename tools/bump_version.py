#!/usr/bin/env python3
"""Bump the Shelfwright version in BOTH editions and the README badge.

    python tools/bump_version.py 1.13.1

Then add a "## v1.13.1" entry to docs/CHANGELOG.md (and optionally
docs/RELEASE_NOTES_v1.13.1.md), commit, and push to main. The Release workflow
(.github/workflows/release.yml) does the rest.
"""
import pathlib
import re
import sys

root = pathlib.Path(__file__).resolve().parent.parent
if len(sys.argv) != 2 or not re.fullmatch(r"\d+\.\d+\.\d+", sys.argv[1]):
    sys.exit("usage: python tools/bump_version.py X.Y.Z")
new = sys.argv[1]

for rel in ("docker/app.py", "windows/app.py"):
    p = root / rel
    s = p.read_text(encoding="utf-8")
    s2, n = re.subn(r'(?m)^VERSION = "[^"]+"', f'VERSION = "{new}"', s)
    if n != 1:
        sys.exit(f"could not find VERSION in {rel}")
    p.write_bytes(s2.encode("utf-8"))
    print("updated", rel)

readme = root / "README.md"
s = readme.read_text(encoding="utf-8")
s = re.sub(r'alt="Version [^"]+" src="https://img.shields.io/badge/version-[^-]+-C2913A"',
           f'alt="Version {new}" src="https://img.shields.io/badge/version-{new}-C2913A"', s)
readme.write_bytes(s.encode("utf-8"))
print("updated README badge")

notes = root / "docs" / f"RELEASE_NOTES_v{new}.md"
print(f"\nNext: add '## v{new}' to docs/CHANGELOG.md"
      + ("" if notes.exists() else f", optionally create {notes.relative_to(root)}")
      + ", commit and push to main - the release is built automatically.")
