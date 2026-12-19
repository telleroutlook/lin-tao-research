"""Mirror pinned, public PDFs without storing binaries or credentials in Git."""
import hashlib
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

TRUSTED = {"lin-tao-research.workspace-627779.chatgpt.site", "zenodo.org",
           "hexagonmath.org", "www.preprints.org"}
MAX_BYTES = 25 * 1024 * 1024


def verified(raw, entry):
    return (len(raw) == entry["bytes"] and raw.startswith(b"%PDF-")
            and hashlib.sha256(raw).hexdigest() == entry["sha256"])


def mirror(keys):
    manifest = json.loads(Path("data/pdf-manifest.json").read_text(encoding="utf-8"))
    cache = Path(".paper-cache")
    cache.mkdir(exist_ok=True)
    seed = os.getenv("PAPER_MEDIA_SEED")
    offline = os.getenv("PAPER_MEDIA_OFFLINE") == "1"

    def fetch(key):
        row = manifest.get(key)
        if not row or row["bytes"] > MAX_BYTES:
            return key, None
        digest = row["sha256"]
        if not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise ValueError(f"Invalid hash for {key}")
        bundled = row.get("bundled")
        if bundled:
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*\.pdf", bundled) or ".." in bundled:
                raise ValueError(f"Invalid bundled PDF name for {key}")
            p = Path("paper-pdf") / bundled
            if not p.is_file() or not verified(p.read_bytes(), row):
                raise ValueError(f"Missing or invalid bundled PDF for {key}")
            return key, p
        target = cache / (digest + ".pdf")
        if target.is_file() and verified(target.read_bytes(), row):
            return key, target
        if seed:
            rel = Path(row["path"])
            if rel.is_absolute() or ".." in rel.parts:
                raise ValueError(f"Invalid seed path for {key}")
            p = Path(seed) / rel
            if p.is_file():
                raw = p.read_bytes()
                if verified(raw, row):
                    target.write_bytes(raw)
                    return key, target
        if not offline:
            for url in row["urls"]:
                target_url = urlsplit(url)
                if target_url.scheme != "https" or target_url.netloc not in TRUSTED:
                    continue
                try:
                    req = Request(url, headers={"User-Agent": "Lin-Tao-public-paper-mirror/1.0",
                                               "Accept": "application/pdf"})
                    with urlopen(req, timeout=9) as res:
                        final = urlsplit(res.geturl())
                        if final.scheme != "https" or final.netloc not in TRUSTED:
                            continue
                        raw = res.read(row["bytes"] + 1)
                    if verified(raw, row):
                        target.write_bytes(raw)
                        return key, target
                except (OSError, ValueError):
                    continue
        return key, None

    with ThreadPoolExecutor(max_workers=12) as pool:
        results = dict(pool.map(fetch, sorted(keys)))
    missing = [k for k in results if not results[k] and k in manifest]
    if missing:
        print("Using official records for unavailable/unmatched mirrors:", ", ".join(missing),
              file=sys.stderr)
    return results
