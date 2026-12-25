#!/usr/bin/env python3
"""
Shelfwright - audiobook & ebook organizer - web edition (for Docker / NAS).

Serves a browser UI that drives the same engine as the desktop app.
Paths are container paths: mount your library at /source (read-only)
and the output folder at /dest via docker-compose.
"""

import csv
import io
import json
import os
import re
import shutil
import threading
import time
import traceback
from flask import Flask, jsonify, request, render_template, Response

import core

VERSION = "1.12.0"

app = Flask(__name__)

# ---------------------------------------------------------------------------
# In-memory state (single-user LAN tool)
# ---------------------------------------------------------------------------
STATE = {
    "books": {},        # id -> core.Book
    "next_id": 1,
    "busy": False,
    "task": "",
    "progress": [0, 0],
    "log": [],          # list of strings
    "lock": threading.Lock(),
}

IS_WINDOWS = os.name == "nt"
DEFAULT_SOURCE = os.environ.get("SOURCE_DIR", "" if IS_WINDOWS else "/source")
DEFAULT_DEST = os.environ.get("DEST_DIR", "" if IS_WINDOWS else "/dest")
if IS_WINDOWS:
    # Folder name kept from the pre-rename days (Library Organizer) so saved plans survive the upgrade.
    _plan_dir = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")),
                             "LibraryOrganizer")
    os.makedirs(_plan_dir, exist_ok=True)
    PLAN_FILE = os.environ.get("PLAN_FILE", os.path.join(_plan_dir, "organizer-plan.json"))
else:
    PLAN_FILE = os.environ.get("PLAN_FILE",
                               os.path.join(DEFAULT_DEST, ".organizer-plan.json"))
BOOK_FIELDS = ("kind", "author", "series", "series_index", "title",
               "src_display", "status", "meta_source", "files", "extras", "narrator")


def save_plan():
    """Persist the current plan so a container restart never loses review work."""
    try:
        with STATE["lock"]:
            data = [{f: getattr(b, f) for f in BOOK_FIELDS}
                    for b in STATE["books"].values()]
            STATE["dirty"] = False
        tmp = PLAN_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
        os.replace(tmp, PLAN_FILE)
    except OSError as e:
        log(f"Could not save plan file ({e}) - review work won't survive a restart.")


def load_plan():
    if not os.path.isfile(PLAN_FILE):
        return
    try:
        with open(PLAN_FILE, encoding="utf-8") as fh:
            data = json.load(fh)
        with STATE["lock"]:
            for rec in data:
                b = core.Book(kind=rec.get("kind", "audio"))
                for f in BOOK_FIELDS:
                    if f in rec:
                        setattr(b, f, rec[f])
                STATE["books"][STATE["next_id"]] = b
                STATE["next_id"] += 1
        log(f"Restored saved plan: {len(data)} book(s) from {PLAN_FILE}")
    except (OSError, ValueError) as e:
        log(f"Could not load saved plan: {e}")


def _mount_report():
    log(f"Shelfwright v{VERSION} starting...")
    if IS_WINDOWS:
        log("Windows edition: use the Browse... buttons to pick your library and an "
            "output folder (they can be on any drive or mapped network share).")
        return
    for name, p, hint in (("Source", DEFAULT_SOURCE, "the ':/source:ro' volume line"),
                          ("Destination", DEFAULT_DEST, "the ':/dest' volume line")):
        if os.path.isdir(p):
            try:
                n = len(os.listdir(p))
                log(f"{name} mount {p}: OK - {n} entr{'y' if n == 1 else 'ies'} visible"
                    + ("  <- EMPTY: is the NAS path on the left of "
                       + hint + " correct?" if n == 0 else ""))
            except OSError as e:
                log(f"{name} mount {p}: PERMISSION PROBLEM - {e}")
        else:
            log(f"{name} mount {p}: MISSING inside the container - check {hint} "
                "in your compose file")


def _autosaver():
    while True:
        time.sleep(30)
        if STATE.get("dirty"):
            save_plan()


def log(msg):
    print(msg, flush=True)          # visible in `docker logs`
    with STATE["lock"]:
        STATE["log"].append(str(msg))
        if len(STATE["log"]) > 5000:
            del STATE["log"][:1000]


def _dup_key(b: core.Book):
    # Two books with the same title but different series positions
    # (box sets 02 and 03 of a series) are different books, not duplicates.
    idx = core.fmt_series_index(b.series_index) if b.series else ""
    return (b.kind, b.author.strip().lower(),
            re.sub(r"\W+", " ", b.title.lower()).strip(), idx)


def _dup_keys(books):
    from collections import Counter
    cnt = Counter(_dup_key(b) for b in books if b.author and b.title)
    return {k for k, v in cnt.items() if v > 1}


def book_json(bid, b: core.Book, layout: str = "nested_series"):
    return {
        "id": bid, "kind": b.kind, "author": b.author, "series": b.series,
        "series_index": core.fmt_series_index(b.series_index), "title": b.title,
        "src": b.src_display, "meta": b.meta_source, "status": b.status,
        "files": len(b.files),
        "dest": b.dest_folder("", layout).lstrip(os.sep) if (b.author or b.title) else "",
    }


def set_busy(task):
    with STATE["lock"]:
        if STATE["busy"]:
            return False
        STATE["busy"], STATE["task"] = True, task
        STATE["progress"] = [0, 0]
        STATE["task_start"] = time.time()
        STATE["cancel"] = False
    return True


def clear_busy():
    with STATE["lock"]:
        STATE["busy"], STATE["task"] = False, ""


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------
@app.get("/")
def index():
    return render_template("index.html",
                           source=DEFAULT_SOURCE, dest=DEFAULT_DEST,
                           have_mutagen=core.HAVE_MUTAGEN, version=VERSION)


# ---------------------------------------------------------------------------
# API: state / books
# ---------------------------------------------------------------------------
@app.get("/api/state")
def api_state():
    since = int(request.args.get("log_since", 0))
    with STATE["lock"]:
        books = STATE["books"]
        counts = {"total": len(books), "ready": 0, "review": 0, "copied": 0,
                  "error": 0, "skipped": 0}
        for b in books.values():
            if b.status == "copied":
                counts["copied"] += 1
            elif b.status == "skipped":
                counts["skipped"] += 1
            elif b.status.startswith("ERROR"):
                counts["error"] += 1
            elif not b.author or not b.title:
                counts["review"] += 1
            else:
                counts["ready"] += 1
        dups = _dup_keys(books.values())
        counts["dups"] = sum(1 for b in books.values()
                             if b.author and b.title and _dup_key(b) in dups)
        return jsonify({
            "busy": STATE["busy"], "task": STATE["task"],
            "progress": STATE["progress"], "counts": counts,
            "elapsed": (time.time() - STATE.get("task_start", time.time())) if STATE["busy"] else 0,
            "log": STATE["log"][since:], "log_next": len(STATE["log"]),
        })


@app.get("/api/books")
def api_books():
    q = request.args.get("q", "").lower().strip()
    status = request.args.get("status", "")
    layout = request.args.get("layout", "nested_series")
    core.NUMBER_FOLDERS = request.args.get("number_folders", "0") == "1"
    page = max(1, int(request.args.get("page", 1)))
    per = min(2000, max(10, int(request.args.get("per_page", 200))))
    with STATE["lock"]:
        dups = _dup_keys(STATE["books"].values())
        items = []
        for bid, b in STATE["books"].items():
            if status == "review" and (b.author and b.title):
                continue
            if status == "copied" and b.status != "copied":
                continue
            if status == "pending" and b.status in ("copied", "skipped"):
                continue
            if status == "skipped" and b.status != "skipped":
                continue
            if status == "dups" and not (b.author and b.title and _dup_key(b) in dups):
                continue
            if q and q not in f"{b.author} {b.series} {b.title} {b.src_display}".lower():
                continue
            items.append((bid, b))
        items.sort(key=lambda x: (x[1].author.lower(), x[1].series.lower(),
                                  core.fmt_series_index(x[1].series_index), x[1].title.lower()))
        total = len(items)
        chunk = items[(page - 1) * per: page * per]
        out = []
        for i, b in chunk:
            j = book_json(i, b, layout)
            j["dup"] = bool(b.author and b.title and _dup_key(b) in dups)
            out.append(j)
        return jsonify({"total": total, "page": page,
                        "pages": max(1, -(-total // per)), "books": out})


@app.post("/api/book/<int:bid>")
def api_edit(bid):
    data = request.get_json(force=True)
    with STATE["lock"]:
        b = STATE["books"].get(bid)
        if not b:
            return jsonify({"error": "not found"}), 404
        for k in ("author", "series", "series_index", "title"):
            if k in data:
                setattr(b, k, str(data[k]).strip())
        if b.status != "copied":
            b.status = "ready" if (b.author and b.title) else "needs review"
        STATE["dirty"] = True
        return jsonify(book_json(bid, b))


@app.delete("/api/book/<int:bid>")
def api_remove(bid):
    with STATE["lock"]:
        STATE["books"].pop(bid, None)
        STATE["dirty"] = True
    return jsonify({"ok": True})


@app.post("/api/book/<int:bid>/skip")
def api_skip(bid):
    with STATE["lock"]:
        b = STATE["books"].get(bid)
        if not b:
            return jsonify({"error": "not found"}), 404
        if b.status == "skipped":
            b.status = "ready" if (b.author and b.title) else "needs review"
        elif b.status != "copied":
            b.status = "skipped"
        STATE["dirty"] = True
        return jsonify(book_json(bid, b))


FORMAT_RANK = {".m4b": 0, ".m4a": 1, ".flac": 2, ".opus": 3, ".ogg": 4, ".mp3": 5,
               ".aac": 6, ".wma": 7,
               ".epub": 0, ".azw3": 1, ".azw": 2, ".mobi": 3, ".pdf": 4}


def _book_stats(b: core.Book):
    size = mtime = 0
    rank = 9
    for f in b.files:
        try:
            st = os.stat(f)
            size += st.st_size
            mtime = max(mtime, st.st_mtime)
        except OSError:
            pass
        rank = min(rank, FORMAT_RANK.get(os.path.splitext(f)[1].lower(), 9))
    return {"size": size, "mtime": mtime, "rank": rank, "nfiles": len(b.files)}


DUP_POLICIES = {
    # policy -> key function: the book with the HIGHEST key is kept
    "keep_newest":      lambda st: (st["mtime"], st["size"]),
    "keep_oldest":      lambda st: (-st["mtime"], st["size"]),
    "keep_largest":     lambda st: (st["size"], st["mtime"]),
    "keep_best_format": lambda st: (-st["rank"], st["size"], st["mtime"]),
    "keep_fewest_files": lambda st: (-st["nfiles"], -st["rank"], st["size"]),
}


@app.post("/api/dedupe")
def api_dedupe():
    """Apply a duplicate policy: in each duplicate group keep one book, skip the rest."""
    policy = (request.get_json(force=True) or {}).get("policy", "manual")
    if policy in ("manual", "keep_all"):
        return jsonify({"ok": True, "groups": 0, "skipped": 0,
                        "note": "keep_all: nothing skipped - duplicates get numbered "
                                "folders at copy time" if policy == "keep_all" else ""})
    if policy not in DUP_POLICIES:
        return jsonify({"error": f"Unknown policy {policy}"}), 400
    keyfn = DUP_POLICIES[policy]
    groups = {}
    with STATE["lock"]:
        for bid, b in STATE["books"].items():
            if b.author and b.title and b.status != "copied":
                groups.setdefault(_dup_key(b), []).append((bid, b))
        n_groups = n_skipped = 0
        for members in groups.values():
            if len(members) < 2:
                continue
            n_groups += 1
            ranked = sorted(members, key=lambda m: keyfn(_book_stats(m[1])), reverse=True)
            keep_id, keep = ranked[0]
            if keep.status == "skipped":
                keep.status = "ready"
            for _, b in ranked[1:]:
                if b.status != "skipped":
                    b.status = "skipped"
                    n_skipped += 1
        STATE["dirty"] = True
    log(f"Duplicate policy '{policy}': {n_groups} group(s) resolved, "
        f"{n_skipped} book(s) skipped. Keepers stay in the plan.")
    return jsonify({"ok": True, "groups": n_groups, "skipped": n_skipped})


@app.post("/api/cancel")
def api_cancel():
    with STATE["lock"]:
        if not STATE["busy"]:
            return jsonify({"error": "Nothing is running"}), 400
        STATE["cancel"] = True
    log("Stop requested - finishing the current book, then stopping...")
    return jsonify({"ok": True})


@app.post("/api/bulk")
def api_bulk():
    data = request.get_json(force=True)
    ids = data.get("ids") or []
    action = data.get("action", "")
    if ids and action in ("skip", "unskip"):
        n = 0
        with STATE["lock"]:
            for bid in ids:
                b = STATE["books"].get(bid)
                if not b or b.status == "copied":
                    continue
                b.status = "skipped" if action == "skip" else (
                    "ready" if (b.author and b.title) else "needs review")
                n += 1
            STATE["dirty"] = True
        log(f"{'Skipped' if action == 'skip' else 'Un-skipped'} {n} book(s).")
        return jsonify({"ok": True, "count": n})
    fields = {k: str(v).strip() for k, v in (data.get("fields") or {}).items()
              if k in ("author", "series", "series_index", "title") and str(v).strip() != ""}
    if not ids or not fields:
        return jsonify({"error": "Select some rows and fill in at least one field"}), 400
    n = 0
    with STATE["lock"]:
        for bid in ids:
            b = STATE["books"].get(bid)
            if not b:
                continue
            for k, v in fields.items():
                setattr(b, k, v)
            if b.status != "copied":
                b.status = "ready" if (b.author and b.title) else "needs review"
            n += 1
        STATE["dirty"] = True
    log(f"Bulk edit applied to {n} book(s): " + ", ".join(f"{k}='{v}'" for k, v in fields.items()))
    return jsonify({"ok": True, "count": n})


@app.get("/api/export.csv")
def api_export():
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["kind", "author", "series", "series_index", "title", "narrator",
                "status", "meta_from", "source_path", "files", "destination"])
    with STATE["lock"]:
        items = sorted(STATE["books"].values(),
                       key=lambda b: (b.author.lower(), b.series.lower(),
                                      core.fmt_series_index(b.series_index), b.title.lower()))
        for b in items:
            w.writerow([b.kind, b.author, b.series, core.fmt_series_index(b.series_index),
                        b.title, getattr(b, "narrator", ""), b.status, b.meta_source,
                        b.src_display, len(b.files),
                        b.dest_folder("").lstrip(os.sep)])
    return Response(buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=library-plan.csv"})


# ---------------------------------------------------------------------------
# API: folder browsing (within container mounts)
# ---------------------------------------------------------------------------
def _windows_drives():
    import string
    return [f"{d}:\\" for d in string.ascii_uppercase if os.path.exists(f"{d}:\\")]


@app.get("/api/browse")
def api_browse():
    raw = request.args.get("path", "") or ("" if IS_WINDOWS else "/")
    if IS_WINDOWS and raw in ("", "/", "\\", "My Computer"):
        return jsonify({"path": "My Computer", "parent": None, "dirs": _windows_drives()})
    path = os.path.normpath(raw)
    if not os.path.isdir(path):
        return jsonify({"error": f"Not a folder: {path}"}), 400
    try:
        dirs = sorted(d for d in os.listdir(path)
                      if os.path.isdir(os.path.join(path, d)) and not d.startswith("."))
    except PermissionError:
        return jsonify({"error": "Permission denied"}), 403
    if IS_WINDOWS:
        parent = os.path.dirname(path.rstrip("\\"))
        if not parent or parent == path or re.fullmatch(r"[A-Za-z]:\\?", path):
            parent = "My Computer"
    else:
        parent = os.path.dirname(path) if path != "/" else None
    return jsonify({"path": path, "parent": parent, "dirs": dirs})


# ---------------------------------------------------------------------------
# API: long-running actions
# ---------------------------------------------------------------------------
@app.post("/api/scan")
def api_scan():
    data = request.get_json(force=True)
    source = data.get("source", DEFAULT_SOURCE)
    if not os.path.isdir(source):
        return jsonify({"error": f"Source folder not found in container: {source}. "
                                 "Check your volume mounts."}), 400
    if not set_busy("scan"):
        return jsonify({"error": "Another task is running"}), 409

    inc_audio = bool(data.get("audio", True))
    inc_ebook = bool(data.get("ebooks", True))
    do_lookup = bool(data.get("lookup", False))
    core.STRIP_ALL_PARENS = bool(data.get("strip_parens", False))
    core.TRUST_FOLDERS = bool(data.get("trust_folders", True))
    core.DISTRUST_JSON = bool(data.get("distrust_json", False))
    core.DISTRUST_OPF = bool(data.get("distrust_opf", False))
    core.DISTRUST_TAGS = bool(data.get("distrust_tags", False))

    def worker():
        try:
            with STATE["lock"]:
                STATE["books"].clear()
                STATE["next_id"] = 1
            log(f"Scanning {source} ...")
            try:
                top = sorted(os.listdir(source))
                if top:
                    log(f"  top level: {len(top)} entries - e.g. "
                        + ", ".join(top[:5]))
                else:
                    log(f"  {source} is EMPTY inside the container. The left side of "
                        "the volume line in your compose file probably points to the "
                        "wrong NAS path.")
            except OSError as e:
                log(f"  cannot list {source}: {e}")
            n = 0
            for b in core.scan_library(source, inc_audio, inc_ebook, log):
                if STATE.get("cancel"):
                    log(f"Scan stopped by user after {n} book(s) - they are in the table.")
                    break
                if do_lookup:
                    found = core.lookup_online(b.title, b.author, b.kind)
                    if found:
                        b.title = found["title"]
                        if found.get("author"):
                            b.author = core.clean_author(found["author"])
                        if found.get("series") and not b.series:
                            b.series = found["series"]
                            b.series_index = found.get("series_index", b.series_index)
                        b.meta_source = found.get("source", "online")
                b.status = "ready" if (b.author and b.title) else "needs review"
                with STATE["lock"]:
                    STATE["books"][STATE["next_id"]] = b
                    STATE["next_id"] += 1
                n += 1
                if n % 100 == 0:
                    log(f"  ... {n} books found so far")
                    with STATE["lock"]:
                        STATE["progress"] = [n, 0]
            if n == 0:
                log("Scan complete: 0 books found. If your library is definitely at "
                    "this path, check that it contains audio (.mp3/.m4b/.flac...) or "
                    "ebook (.epub/.mobi/.azw3/.pdf) files, and that the volume line "
                    "in the compose file points at the right NAS folder.")
            else:
                log(f"Scan complete: {n} book(s) found. Review anything orange, then Copy.")
            save_plan()
        except Exception:
            log("Scan failed:\n" + traceback.format_exc())
        finally:
            clear_busy()

    threading.Thread(target=worker, daemon=True).start()
    return jsonify({"ok": True})


@app.post("/api/lookup")
def api_lookup():
    data = request.get_json(force=True)
    ids = data.get("ids") or []
    if data.get("all_review"):
        with STATE["lock"]:
            ids = [i for i, b in STATE["books"].items()
                   if (not b.author or not b.title) and b.status != "copied"]
    if not ids:
        return jsonify({"error": "No books selected"}), 400
    if not set_busy("lookup"):
        return jsonify({"error": "Another task is running"}), 409

    def worker():
        try:
            for n, bid in enumerate(ids, 1):
                if STATE.get("cancel"):
                    log(f"Lookup stopped by user after {n - 1} book(s).")
                    break
                with STATE["lock"]:
                    b = STATE["books"].get(bid)
                    STATE["progress"] = [n, len(ids)]
                if not b:
                    continue
                found = core.lookup_online(b.title, b.author, b.kind)
                if found:
                    b.title = found["title"]
                    if found.get("author"):
                        b.author = core.clean_author(found["author"])
                    if found.get("series") and not b.series:
                        b.series = found["series"]
                        b.series_index = found.get("series_index", b.series_index)
                    b.meta_source = found.get("source", "online")
                    if b.status != "copied":
                        b.status = "ready" if (b.author and b.title) else "needs review"
                    log(f"Lookup OK ({found.get('source')}): {b.author} - {b.title}")
                else:
                    log(f"Lookup: no confident match for '{b.title}'")
            log(f"Lookup finished for {len(ids)} book(s).")
            save_plan()
        except Exception:
            log("Lookup failed:\n" + traceback.format_exc())
        finally:
            clear_busy()

    threading.Thread(target=worker, daemon=True).start()
    return jsonify({"ok": True, "count": len(ids)})


@app.post("/api/copy")
def api_copy():
    data = request.get_json(force=True)
    dest = data.get("dest", DEFAULT_DEST)
    source = os.path.normpath(data.get("source", DEFAULT_SOURCE))
    if os.path.normpath(dest).startswith(source + os.sep) or os.path.normpath(dest) == source:
        return jsonify({"error": "Destination must not be inside the source folder."}), 400
    try:
        os.makedirs(dest, exist_ok=True)
    except OSError as e:
        return jsonify({"error": f"Cannot create destination {dest}: {e}. "
                                 "Is the /dest volume mounted read-write?"}), 400
    with STATE["lock"]:
        todo = [(i, b) for i, b in STATE["books"].items()
                if b.status not in ("copied", "skipped")]
    if not todo:
        return jsonify({"error": "Nothing to copy"}), 400

    # Collision pre-check: two different books resolving to the same folder
    # (easy to hit with the flat / Title-only layouts)
    layout_check = data.get("layout", "nested_series")
    core.NUMBER_FOLDERS = bool(data.get("number_folders", False))
    keep_all = data.get("dup_policy") == "keep_all"
    if not data.get("force") and not keep_all:
        seen, collisions = {}, 0
        for _, b in todo:
            d = b.dest_folder(dest, layout_check).lower()
            collisions += 1 if d in seen else 0
            seen[d] = True
        if collisions:
            return jsonify({"error": f"{collisions} book(s) would land in a folder another "
                            "book already uses with this structure - their files would be "
                            "mixed together. Review duplicates or pick a more specific "
                            "structure (e.g. one that includes the author)."}), 507

    # Disk-space pre-check: refuse (overridably) if the destination can't hold it
    if not data.get("force"):
        need = 0
        for _, b in todo:
            for f in b.files + b.extras:
                try:
                    need += os.path.getsize(f)
                except OSError:
                    pass
        free = shutil.disk_usage(dest).free
        if need > free * 0.98:
            gb = 1024 ** 3
            return jsonify({"error": f"Not enough space: this copy needs about "
                            f"{need/gb:.1f} GB but the destination has only "
                            f"{free/gb:.1f} GB free.", "code": "space"}), 507

    write_opf = bool(data.get("write_opf", True))
    layout = data.get("layout", "nested_series")
    rename_parts = bool(data.get("rename_parts", False))
    write_json = bool(data.get("write_json", True))
    embed = bool(data.get("embed", True))
    if not set_busy("copy"):
        return jsonify({"error": "Another task is running"}), 409

    def worker():
        done = 0
        used = set()
        try:
            for n, (bid, b) in enumerate(todo, 1):
                if STATE.get("cancel"):
                    log(f"Copy stopped by user - {done} book(s) copied so far; "
                        "already-copied books will be skipped next run.")
                    break
                with STATE["lock"]:
                    STATE["progress"] = [n, len(todo)]
                override = None
                if keep_all:
                    base = b.dest_folder(dest, layout)
                    cand, k = base, 2
                    while cand.lower() in used or (cand != base and os.path.isdir(cand)):
                        cand = f"{base} ({k})"
                        k += 1
                    used.add(cand.lower())
                    override = cand if cand != base else None
                try:
                    folder = core.copy_book(b, dest, log, write_opf=write_opf,
                                            layout=layout, rename_parts=rename_parts,
                                            folder_override=override,
                                            write_json=write_json, embed=embed)
                    b.status = "copied"
                    done += 1
                    log(f"Copied: {os.path.relpath(folder, dest)}")
                except Exception as e:
                    b.status = f"ERROR: {e}"
                    log(f"ERROR copying '{b.title}': {e}")
            log(f"Finished: {done}/{len(todo)} book(s) copied to {dest}")
            log("Point Audiobookshelf or Calibre at that folder to import.")
            save_plan()
        finally:
            clear_busy()

    threading.Thread(target=worker, daemon=True).start()
    return jsonify({"ok": True, "count": len(todo)})


load_plan()
_mount_report()
threading.Thread(target=_autosaver, daemon=True).start()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8765))
    host = os.environ.get("HOST", "127.0.0.1" if IS_WINDOWS else "0.0.0.0")
    print(f"Shelfwright web UI on http://{host}:{port}", flush=True)
    try:
        from waitress import serve
        serve(app, host=host, port=port, threads=8)
    except ImportError:
        app.run(host=host, port=port, threaded=True)
