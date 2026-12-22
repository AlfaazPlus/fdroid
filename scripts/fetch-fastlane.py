#!/usr/bin/env python3
"""Pull Fastlane metadata (descriptions, icons, screenshots, changelogs)
from each enabled app's GitHub repository into fdroid/metadata/<packageId>/.

fdroidserver natively reads Fastlane metadata stored under
fdroid/metadata/<packageId>/<locale>/ (including images/ and phoneScreenshots/).
Uses only the Python standard library.
"""

from __future__ import annotations

import io
import json
import os
import shutil
import sys
import tarfile
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APPS_FILE = ROOT / "apps.json"
METADATA_DIR = ROOT / "fdroid" / "metadata"


def github_request(url: str) -> urllib.request.Request:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "AlfaazPlus-FDroid-Builder",
    }
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return urllib.request.Request(url, headers=headers)


def fetch_tarball(repo: str, ref: str | None) -> bytes:
    url = f"https://api.github.com/repos/{repo}/tarball"
    if ref:
        url = f"{url}/{ref}"
    req = github_request(url)
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return resp.read()
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:300]
        raise RuntimeError(f"GitHub API error {exc.code} fetching tarball for {repo}: {body}") from exc


def extract_fastlane(tar_bytes: bytes, fastlane_path: str, dest_dir: Path) -> tuple[int, int]:
    prefix_rel = fastlane_path.strip("/") + "/"
    if dest_dir.exists():
        shutil.rmtree(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)

    locales: set[str] = set()
    files_written = 0

    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:*") as tf:
        for member in tf.getmembers():
            if not member.isfile():
                continue

            parts = member.name.split("/", 1)
            if len(parts) < 2:
                continue
            repo_rel = parts[1]
            if not repo_rel.startswith(prefix_rel):
                continue

            rel_str = repo_rel[len(prefix_rel):]
            rel_path = Path(rel_str)
            if rel_path.is_absolute() or ".." in rel_path.parts:
                continue

            out_path = (dest_dir / rel_path).resolve()
            if not str(out_path).startswith(str(dest_dir.resolve()) + os.sep):
                continue

            out_path.parent.mkdir(parents=True, exist_ok=True)
            src = tf.extractfile(member)
            if src is None:
                continue
            with src, out_path.open("wb") as out:
                shutil.copyfileobj(src, out)

            if rel_path.parts:
                locales.add(rel_path.parts[0])
            files_written += 1

    return len(locales), files_written


def main() -> int:
    config = json.loads(APPS_FILE.read_text(encoding="utf-8"))
    enabled_apps = [app for app in config.get("apps", []) if app.get("enabled", True)]

    for app in enabled_apps:
        fastlane_path = app.get("fastlanePath")
        if not fastlane_path:
            print(f"==> Skipping Fastlane metadata for {app['name']} (not configured)")
            continue

        pkg_id = app["id"]
        repo = app["githubRepo"]
        ref = app.get("fastlaneRef")
        dest_dir = METADATA_DIR / pkg_id

        print(f"==> Fetching Fastlane metadata for {app['name']} ({repo}:{fastlane_path})")
        tar_bytes = fetch_tarball(repo, ref)
        locale_count, file_count = extract_fastlane(tar_bytes, fastlane_path, dest_dir)

        if file_count == 0:
            print(
                f"ERROR: No files found under '{fastlane_path}' in {repo}",
                file=sys.stderr,
            )
            return 1

        print(f"    Synced {file_count} file(s) across {locale_count} locale(s) -> {dest_dir}")

    print("All Fastlane metadata synced successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
