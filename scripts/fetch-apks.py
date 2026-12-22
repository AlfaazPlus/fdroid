#!/usr/bin/env python3
"""Download the latest signed release APKs listed in apps.json into fdroid/repo/.

Uses only the Python standard library. Verifies SHA-256 digests whenever
GitHub's Releases API provides one, and fails loudly if any enabled app
produces zero APKs or exceeds GitHub Pages' 100 MB per-file limit.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APPS_FILE = ROOT / "apps.json"
REPO_DIR = ROOT / "fdroid" / "repo"
MAX_APK_BYTES = 95 * 1024 * 1024  # Safely under GitHub Pages' 100 MB per-file limit
EXCLUDED_NAME_RE = re.compile(r"(debug|unsigned|unaligned)", re.IGNORECASE)


def github_request(url: str) -> urllib.request.Request:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "AlfaazPlus-FDroid-Builder",
    }
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return urllib.request.Request(url, headers=headers)


def fetch_json(url: str) -> object:
    req = github_request(url)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:300]
        raise RuntimeError(f"GitHub API error {exc.code} for {url}: {body}") from exc


def download_file(url: str, dest: Path) -> tuple[int, str]:
    req = urllib.request.Request(url, headers={"User-Agent": "AlfaazPlus-FDroid-Builder"})
    sha256 = hashlib.sha256()
    size = 0
    tmp = dest.with_suffix(dest.suffix + ".part")

    with urllib.request.urlopen(req, timeout=180) as resp, tmp.open("wb") as out:
        while chunk := resp.read(1024 * 1024):
            size += len(chunk)
            if size > MAX_APK_BYTES:
                out.close()
                tmp.unlink(missing_ok=True)
                raise RuntimeError(f"APK {dest.name} exceeds {MAX_APK_BYTES // (1024 * 1024)} MB limit")
            sha256.update(chunk)
            out.write(chunk)

    tmp.replace(dest)
    return size, sha256.hexdigest()


def safe_filename(package_id: str, tag: str, asset_name: str) -> str:
    clean_tag = re.sub(r"[^A-Za-z0-9._-]+", "-", tag).strip("-")
    clean_asset = re.sub(r"[^A-Za-z0-9._-]+", "-", asset_name).strip("-")
    return f"{package_id}_{clean_tag}_{clean_asset}"


def select_apk_assets(release: dict, pattern: re.Pattern[str]) -> list[dict]:
    assets = release.get("assets") or []
    matches = []
    for asset in assets:
        name = asset.get("name", "")
        if not name.lower().endswith(".apk"):
            continue
        if EXCLUDED_NAME_RE.search(name):
            continue
        if pattern.match(name):
            matches.append(asset)
    return matches


def main() -> int:
    config = json.loads(APPS_FILE.read_text(encoding="utf-8"))
    enabled_apps = [app for app in config.get("apps", []) if app.get("enabled", True)]
    if not enabled_apps:
        print("ERROR: No enabled apps found in apps.json", file=sys.stderr)
        return 1

    REPO_DIR.mkdir(parents=True, exist_ok=True)

    for app in enabled_apps:
        pkg_id = app["id"]
        repo = app["githubRepo"]
        keep = max(1, int(app.get("keepReleases", 2)))
        pattern = re.compile(app.get("assetPattern", r"^.*\.apk$"))

        print(f"==> Fetching releases for {app['name']} ({repo}), keeping latest {keep}")
        releases = fetch_json(f"https://api.github.com/repos/{repo}/releases?per_page=15")
        if not isinstance(releases, list):
            raise RuntimeError(f"Unexpected releases response for {repo}")

        downloaded_for_app = 0
        kept_releases = 0

        for release in releases:
            if release.get("draft") or release.get("prerelease"):
                continue

            tag = release.get("tag_name") or "unknown"
            apk_assets = select_apk_assets(release, pattern)
            if not apk_assets:
                print(f"    Skipping release {tag}: no matching release APK asset")
                continue

            for asset in apk_assets:
                name = asset["name"]
                url = asset["browser_download_url"]
                expected_digest = asset.get("digest") or ""
                dest = REPO_DIR / safe_filename(pkg_id, tag, name)

                print(f"    Downloading {tag}/{name} -> {dest.name}")
                size, actual_sha256 = download_file(url, dest)

                if expected_digest.startswith("sha256:"):
                    expected_sha256 = expected_digest.split(":", 1)[1].lower()
                    if actual_sha256 != expected_sha256:
                        dest.unlink(missing_ok=True)
                        raise RuntimeError(
                            f"SHA-256 mismatch for {dest.name}: "
                            f"expected {expected_sha256}, got {actual_sha256}"
                        )
                    print(f"    Verified SHA-256 ({size / (1024 * 1024):.1f} MB)")
                else:
                    print(f"    Downloaded ({size / (1024 * 1024):.1f} MB, sha256={actual_sha256[:12]}...)")

                # `fdroid update --use-date-from-apk` reads the APK's mtime as its "added" date
                published = release.get("published_at") or asset.get("updated_at")
                if published:
                    ts = dt.datetime.fromisoformat(published.replace("Z", "+00:00")).timestamp()
                    os.utime(dest, (ts, ts))

                downloaded_for_app += 1

            kept_releases += 1
            if kept_releases >= keep:
                break

        if downloaded_for_app == 0:
            print(f"ERROR: Downloaded 0 APKs for enabled app {pkg_id} ({repo})", file=sys.stderr)
            return 1

    print("All enabled APKs fetched successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
