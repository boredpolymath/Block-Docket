#!/usr/bin/env python3
"""Refresh the credential-free token sale catalog for disk or GitHub Pages."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

from launchpad_sources import sources, download

LOCAL_PREFIX = "window.cryptoResearchLocalIcoCatalog = "
OPTIONAL_PUBLIC_PROVIDERS = ("cakepad", "coinlist", "fjord")


def public_collectors(collectors, permitted):
    allowed = {"metadao", *permitted}
    return {key: fetch for key, fetch in collectors.items() if key.split(":", 1)[0] in allowed}


def remove_announcement_text(snapshot):
    for row in snapshot["sales"]:
        if "starter" in row:
            row["starter"] = {key: value for key, value in row["starter"].items() if key != "unlockNote"}


def read_snapshot(path, prior_url):
    try:
        if path.exists():
            payload = path.read_text(encoding="utf-8").strip()
            if payload.startswith(LOCAL_PREFIX):
                payload = payload[len(LOCAL_PREFIX):].removesuffix(";")
        elif prior_url:
            payload = download(prior_url)
        else:
            return {}
        snapshot = json.loads(payload)
        return snapshot if snapshot.get("version") == 1 else {}
    except (OSError, AttributeError, ValueError):
        return {}


def refresh(collectors, previous, *, allow_cached=False):
    checked = datetime.now(timezone.utc).isoformat()
    old = previous.get("sales", [])
    prior = {}
    for row in old:
        if isinstance(row, dict) and isinstance(row.get("catalogSource"), str):
            prior.setdefault(row["catalogSource"], []).append(row)
    catalog = {}
    failed = []

    def collect(provider):
        key, fetch = provider
        try:
            rows = fetch()
            return key, rows, None
        except Exception as error:
            return key, [], error

    with ThreadPoolExecutor(max_workers=5) as pool:
        for key, rows, error in pool.map(collect, collectors.items()):
            if error is not None:
                failed.append(key)
                print(f"{key}: {error}", file=sys.stderr)
                for row in prior.get(key, []):
                    catalog[row["id"]] = row
                continue
            for row in rows:
                catalog[row["id"]] = {**row, "catalogSource": key, "checkedAt": checked}
            # Announcement feeds roll over. Keep dated listings from earlier refreshes.
            if key in ("coinlist", "cakepad"):
                for row in prior.get(key, []):
                    catalog.setdefault(row["id"], row)
            print(f"{key}: {len(rows)} sales")
    if len(failed) == len(collectors) and not (allow_cached and previous.get("version") == 1):
        raise RuntimeError("No launchpad sources could be refreshed")
    return {
        "version": 1,
        "checkedAt": checked,
        "unavailable": failed,
        "sales": sorted(catalog.values(), key=lambda row: (row["name"].casefold(), row["id"])),
    }


def write_snapshot(path, snapshot, local):
    payload = json.dumps(snapshot, ensure_ascii=True, separators=(",", ":"))
    if local:
        payload = LOCAL_PREFIX + payload + ";"
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as temp:
        target = Path(temp.name)
        try:
            temp.write(payload + "\n")
            temp.close()
            target.replace(path)
        finally:
            target.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--local", action="store_true", help="write a local script beside the dashboard")
    parser.add_argument("--prior-url", help="previous GitHub Pages catalog, used if a provider is unavailable")
    parser.add_argument("--permit-public-source", action="append", choices=OPTIONAL_PUBLIC_PROVIDERS,
                        default=[], help="include a provider with permission to republish its listings")
    args = parser.parse_args()
    if args.output.suffix != (".js" if args.local else ".json"):
        parser.error("use a .js filename with --local and a .json filename for Pages")
    if args.prior_url and urlsplit(args.prior_url).scheme != "https":
        parser.error("the previous Pages catalog must use HTTPS")
    if args.local and args.permit_public_source:
        parser.error("--permit-public-source applies to Pages builds only")
    previous = read_snapshot(args.output, args.prior_url)
    collectors = sources() if args.local else public_collectors(sources(), args.permit_public_source)
    try:
        snapshot = refresh(collectors, previous, allow_cached=not args.local)
        if not args.local:
            remove_announcement_text(snapshot)
        write_snapshot(args.output, snapshot, args.local)
    except (OSError, ValueError, RuntimeError) as error:
        print(f"ICO catalog refresh failed: {error}", file=sys.stderr)
        return 1
    print(f"Saved {len(snapshot['sales'])} sale listings")
    return 0


if __name__ == "__main__":
    sys.exit(main())
