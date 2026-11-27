"""Week 1 - Extract.

Downloads Cricsheet ZIPs and the people register, and writes only the files that are
new or revised (hash-compare against a manifest). Also restores locally deleted files
and reports matches Cricsheet has withdrawn.

Run from the repo root:  python extract/download.py
"""
import hashlib
import io
import json
import pathlib
import time
import zipfile

import requests

SOURCES = {
    "psl":  "https://cricsheet.org/downloads/psl_male_json.zip",
    "t20i": "https://cricsheet.org/downloads/t20s_male_json.zip",
}
REGISTER_URL = "https://cricsheet.org/register/people.csv"

DATA_DIR = pathlib.Path("data")
RAW_DIR = DATA_DIR / "raw"
REGISTER_PATH = DATA_DIR / "register" / "people.csv"
MANIFEST = DATA_DIR / "manifest.json"          # outside raw/ so globs over raw/ never see it
HEADERS = {"User-Agent": "psl-vs-t20i-etl/1.0 (personal research project)"}


def load_manifest() -> dict:
    if MANIFEST.exists():
        return json.loads(MANIFEST.read_text(encoding="utf-8"))
    return {}


def save_manifest(manifest: dict) -> None:
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    tmp = MANIFEST.with_suffix(".tmp")
    tmp.write_text(json.dumps(manifest, indent=1, sort_keys=True), encoding="utf-8")
    tmp.replace(MANIFEST)                       # atomic: never leaves a half-written manifest


def fetch(url: str, retries: int = 8) -> bytes:
    """Stream to data/downloads/<file>.part, resuming with HTTP Range after a dropped connection."""
    part = DATA_DIR / "downloads" / (url.rsplit("/", 1)[-1] + ".part")
    part.parent.mkdir(parents=True, exist_ok=True)
    part.unlink(missing_ok=True)                 # fresh download each run; resume only within a run
    for attempt in range(1, retries + 1):
        have = part.stat().st_size if part.exists() else 0
        headers = {**HEADERS, **({"Range": f"bytes={have}-"} if have else {})}
        try:
            with requests.get(url, headers=headers, stream=True, timeout=(15, 60)) as r:
                if r.status_code == 416:         # already have every byte
                    break
                r.raise_for_status()
                if have and r.status_code != 206:  # server ignored Range: start over
                    have = 0
                total = have + int(r.headers.get("Content-Length", 0))
                with open(part, "ab" if have else "wb") as f:
                    done, next_report = have, have + 5_000_000
                    for chunk in r.iter_content(256 * 1024):
                        f.write(chunk)
                        done += len(chunk)
                        if done >= next_report:
                            print(f"  {url.rsplit('/', 1)[-1]}: {done / 1e6:.0f}/{total / 1e6:.0f} MB",
                                  flush=True)
                            next_report += 5_000_000
            break
        except (requests.ConnectionError, requests.Timeout) as e:
            wait = min(60, 5 * attempt)
            print(f"  connection problem (attempt {attempt}/{retries}): {type(e).__name__}; "
                  f"retrying in {wait}s", flush=True)
            time.sleep(wait)
    else:
        raise RuntimeError(f"giving up on {url} after {retries} attempts")
    data = part.read_bytes()
    part.unlink()
    return data


def download_comp(comp: str, url: str, manifest: dict) -> dict:
    target = RAW_DIR / comp
    target.mkdir(parents=True, exist_ok=True)

    new, revised, seen = [], [], set()
    with zipfile.ZipFile(io.BytesIO(fetch(url))) as z:
        for name in z.namelist():
            if not name.endswith(".json"):
                continue                       # skips README.txt
            data = z.read(name)
            digest = hashlib.md5(data).hexdigest()
            key = f"{comp}/{name}"
            seen.add(key)
            path = target / name
            if manifest.get(key) != digest or not path.exists():   # new, revised (E44) or deleted locally
                (revised if key in manifest else new).append(key)
                path.write_bytes(data)
                manifest[key] = digest

    # Files Cricsheet no longer ships: report, keep the local copy, drop from manifest.
    withdrawn = sorted(k for k in manifest if k.startswith(f"{comp}/") and k not in seen)
    for k in withdrawn:
        del manifest[k]

    print(f"[{comp}] {len(seen):,} in zip | {len(new):,} new | {len(revised):,} revised/restored"
          f" | {len(withdrawn):,} withdrawn")
    if withdrawn:
        print(f"[{comp}] withdrawn: {withdrawn[:10]}{' ...' if len(withdrawn) > 10 else ''}")
    return {"new": new, "revised": revised, "withdrawn": withdrawn}


def download_register(manifest: dict) -> bool:
    data = fetch(REGISTER_URL)
    digest = hashlib.md5(data).hexdigest()
    changed = manifest.get("register/people.csv") != digest or not REGISTER_PATH.exists()
    if changed:
        REGISTER_PATH.parent.mkdir(parents=True, exist_ok=True)
        REGISTER_PATH.write_bytes(data)
        manifest["register/people.csv"] = digest
    print(f"[register] people.csv {'updated' if changed else 'unchanged'}")
    return changed


def main() -> dict:
    manifest = load_manifest()
    changes = {}
    for comp, url in SOURCES.items():
        changes[comp] = download_comp(comp, url, manifest)
        save_manifest(manifest)                # save per competition so progress isn't lost
    changes["register"] = download_register(manifest)
    save_manifest(manifest)
    return changes


if __name__ == "__main__":
    main()
