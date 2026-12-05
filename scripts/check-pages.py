#!/usr/bin/env python3
"""Validate a staged Block Docket site without a web server or network access."""

import json
from html.parser import HTMLParser
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit


class Dashboard(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.scripts = []
        self.in_script = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "link":
            self.links.append((attrs["rel"], attrs["href"]))
        self.in_script = tag == "script"

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_script = False

    def handle_data(self, data):
        if self.in_script:
            self.scripts.append(data)


def check(site, *, require_catalog):
    def demand(condition, message):
        if not condition:
            raise ValueError(message)

    def asset(reference):
        url = urlsplit(reference)
        path = (site / unquote(url.path)).resolve()
        demand(not url.scheme and not url.netloc and path.is_relative_to(site) and path.is_file(),
               f"Missing or non-portable site asset: {reference}")
        return path

    files = {item.relative_to(site).as_posix() for item in site.rglob("*") if item.is_file()}
    expected = {"index.html", "LICENSE", "THIRD_PARTY_NOTICES.md", "block-docket.webmanifest",
                "ico-catalog.json", "analytics.js", "analytics.css", "block-docket-worker.js", "block-docket-icons/block-token.svg"}
    expected.update(f"block-docket-icons/block-token-{size}.png" for size in (32, 180, 192, 512))
    demand(files <= expected, f"Unexpected public files: {sorted(files - expected)}")
    mandatory = expected if require_catalog else expected - {"ico-catalog.json"}
    demand(mandatory <= files, f"Missing public files: {sorted(mandatory - files)}")

    html = asset("index.html").read_text(encoding="utf-8")
    page = Dashboard()
    page.feed(html)
    demand("<title>Block Docket</title>" in html, "Incorrect dashboard title")
    demand({"manifest", "apple-touch-icon", "icon"} <= {rel for rel, _ in page.links},
           "Dashboard icon or manifest links are missing")
    for _, href in page.links:
        if not href.startswith("data:"):
            asset(href)
    subprocess.run(["node", "--check", "-"], input="\n".join(page.scripts), text=True, check=True)
    for script in ("block-docket-worker.js", "analytics.js"):
        subprocess.run(["node", "--check", str(asset(script))], check=True)
    manifest = json.loads(asset("block-docket.webmanifest").read_text(encoding="utf-8"))
    demand(manifest["start_url"] == manifest["scope"] == "./" and manifest["display"] == "standalone",
           "Manifest must launch as a standalone app within the project path")
    demand(manifest["id"] == "/Block-Docket/", "Manifest ID must identify the Block Docket project")
    demand(manifest["name"] == "Block Docket", "Incorrect manifest name")
    demand({icon["sizes"] for icon in manifest["icons"]} == {"192x192", "512x512"}, "Missing app icon sizes")
    for icon in manifest["icons"]:
        png = asset(icon["src"]).read_bytes()
        match = re.fullmatch(r"(\d+)x(\d+)", icon["sizes"])
        demand(png.startswith(b"\x89PNG\r\n\x1a\n") and len(png) >= 24 and match and
               (int.from_bytes(png[16:20], "big"), int.from_bytes(png[20:24], "big")) ==
               tuple(map(int, match.groups())), f"Incorrect icon size: {icon['src']}")

    if "ico-catalog.json" in files:
        catalog = json.loads(asset("ico-catalog.json").read_text(encoding="utf-8"))
        demand(catalog["version"] == 1 and isinstance(catalog["sales"], list), "Invalid public catalog schema")
        for row in catalog["sales"]:
            url = urlsplit(row["sourceUrl"])
            demand(url.scheme == "https" and url.hostname and not url.username and not url.password,
                   "Invalid public sale source URL")
            demand(not (row.get("starter") or {}).get("unlockNote"),
                   "Public catalog contains announcement text")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path)
    parser.add_argument("--require-catalog", action="store_true")
    args = parser.parse_args()
    try:
        check(args.site.resolve(), require_catalog=args.require_catalog)
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        sys.exit(f"Pages validation failed: {error}")
    print("Pages package checks passed.")
