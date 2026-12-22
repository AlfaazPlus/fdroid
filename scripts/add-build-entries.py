#!/usr/bin/env python3
"""Append a Builds: entry for every downloaded APK to fdroid/metadata/<packageId>.yml.

fdroidserver only attaches changelogs (whatsNew / "What's new") to index-v2
versions that have a matching Builds: entry, which binary-only repos lack.
Requires fdroidserver to be installed (for APK parsing).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from fdroidserver.common import get_apk_id

ROOT = Path(__file__).resolve().parent.parent
APPS_FILE = ROOT / "apps.json"
FDROID_DIR = ROOT / "fdroid"
REPO_DIR = FDROID_DIR / "repo"
METADATA_DIR = FDROID_DIR / "metadata"


def main() -> int:
    config = json.loads(APPS_FILE.read_text(encoding="utf-8"))
    enabled_apps = [app for app in config.get("apps", []) if app.get("enabled", True)]

    for app in enabled_apps:
        pkg_id = app["id"]
        metadata_file = METADATA_DIR / f"{pkg_id}.yml"
        if not metadata_file.is_file():
            print(f"ERROR: Missing metadata file {metadata_file}", file=sys.stderr)
            return 1

        text = metadata_file.read_text(encoding="utf-8")
        if any(line.startswith("Builds:") for line in text.splitlines()):
            print(f"==> {pkg_id}: metadata already defines Builds, leaving it untouched")
            continue

        versions: dict[int, str] = {}
        for apk in sorted(REPO_DIR.glob(f"{pkg_id}_*.apk")):
            appid, version_code, version_name = get_apk_id(str(apk))
            if appid != pkg_id:
                print(f"ERROR: {apk.name} has package id {appid}, expected {pkg_id}", file=sys.stderr)
                return 1
            versions[int(version_code)] = str(version_name or version_code)

        if not versions:
            print(f"ERROR: No APKs found for {pkg_id} in {REPO_DIR}", file=sys.stderr)
            return 1

        lines = ["", "Builds:"]
        for version_code in sorted(versions):
            lines.append(f"  - versionName: {json.dumps(versions[version_code])}")
            lines.append(f"    versionCode: {version_code}")

        metadata_file.write_text(text.rstrip("\n") + "\n" + "\n".join(lines) + "\n", encoding="utf-8")
        print(f"==> {pkg_id}: added {len(versions)} Builds entries ({', '.join(map(str, sorted(versions)))})")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
