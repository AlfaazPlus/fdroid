#!/usr/bin/env python3
"""Validate generated F-Droid repository before deploying to GitHub Pages."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APPS_FILE = ROOT / "apps.json"
REPO_DIR = ROOT / "fdroid" / "repo"

REQUIRED_FILES = ("index-v1.jar", "index-v2.json", "entry.jar")
WARN_TOTAL_BYTES = 700 * 1024 * 1024
MAX_TOTAL_BYTES = 950 * 1024 * 1024  # Safely under GitHub Pages' 1 GB limit


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    apps_cfg = json.loads(APPS_FILE.read_text(encoding="utf-8"))
    expected_url = apps_cfg["repoUrl"].rstrip("/")
    enabled_ids = [app["id"] for app in apps_cfg.get("apps", []) if app.get("enabled", True)]

    errors: list[str] = []

    for filename in REQUIRED_FILES:
        path = REPO_DIR / filename
        if not path.is_file() or path.stat().st_size == 0:
            errors.append(f"Missing or empty required file: {path}")

    index_path = REPO_DIR / "index-v2.json"
    if not index_path.is_file():
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    index = json.loads(index_path.read_text(encoding="utf-8"))
    repo_addr = (index.get("repo") or {}).get("address", "").rstrip("/")
    if repo_addr != expected_url:
        errors.append(f"repo.address mismatch: expected {expected_url}, got {repo_addr}")

    packages = index.get("packages") or {}
    for pkg_id in enabled_ids:
        if pkg_id not in packages:
            errors.append(f"Enabled app missing from index-v2.json: {pkg_id}")
            continue

        versions = (packages[pkg_id].get("versions") or {})
        if not versions:
            errors.append(f"Package {pkg_id} has zero versions in index-v2.json")
            continue

        for ver_id, ver_data in versions.items():
            file_info = ver_data.get("file") or {}
            rel_name = file_info.get("name", "").lstrip("/")
            expected_sha = (file_info.get("sha256") or "").lower()
            apk_path = REPO_DIR / rel_name

            if not rel_name or not apk_path.is_file():
                errors.append(f"Missing APK referenced by {pkg_id} ({ver_id}): {rel_name}")
                continue

            if expected_sha:
                actual_sha = sha256_file(apk_path)
                if actual_sha != expected_sha:
                    errors.append(
                        f"SHA-256 mismatch for {rel_name}: "
                        f"index has {expected_sha}, file has {actual_sha}"
                    )

    total_bytes = sum(p.stat().st_size for p in REPO_DIR.rglob("*") if p.is_file())
    total_mb = total_bytes / (1024 * 1024)
    if total_bytes > MAX_TOTAL_BYTES:
        errors.append(f"Repository size ({total_mb:.1f} MB) exceeds safety limit ({MAX_TOTAL_BYTES // (1024 * 1024)} MB)")
    elif total_bytes > WARN_TOTAL_BYTES:
        print(f"WARNING: Repository size is {total_mb:.1f} MB (approaching GitHub Pages 1 GB limit)")

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    print(
        f"Validation passed: {len(enabled_ids)} app(s), "
        f"repo={repo_addr}, total size={total_mb:.1f} MB."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
