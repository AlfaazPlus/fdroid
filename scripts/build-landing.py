#!/usr/bin/env python3
"""Generate a clean static landing page at site/index.html from index-v2.json."""

from __future__ import annotations

import html
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
REPO_DIR = ROOT / "fdroid" / "repo"
OUT_FILE = ROOT / "site" / "index.html"


def get_sha256_fingerprint(entry_jar: Path) -> str:
    try:
        out = subprocess.check_output(
            ["keytool", "-printcert", "-jarfile", str(entry_jar)],
            stderr=subprocess.STDOUT,
            text=True,
        )
    except (FileNotFoundError, subprocess.CalledProcessError):
        return ""
    match = re.search(r"SHA256:\s*([0-9A-Fa-f:]+)", out)
    if not match:
        return ""
    return match.group(1).upper().replace(":", " ")


def pick_localized(value: object, fallback: str = "") -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return str(value.get("en-US") or next(iter(value.values()), fallback))
    return fallback


def main() -> int:
    index = json.loads((REPO_DIR / "index-v2.json").read_text(encoding="utf-8"))
    repo_info = index.get("repo") or {}
    repo_url = str(repo_info.get("address") or "https://fdroid.alfaazplus.com/repo").rstrip("/")
    repo_name = pick_localized(repo_info.get("name"), "AlfaazPlus")
    repo_desc = pick_localized(
        repo_info.get("description"),
        "Official F-Droid repository for open-source Android apps by AlfaazPlus.",
    )

    fingerprint = get_sha256_fingerprint(REPO_DIR / "entry.jar")
    fingerprint_compact = fingerprint.replace(" ", "")
    fdroid_uri = f"fdroidrepos://{repo_url.removeprefix('https://')}"
    if fingerprint_compact:
        fdroid_uri += f"?fingerprint={quote(fingerprint_compact)}"

    app_cards = []
    for pkg_id, pkg in sorted((index.get("packages") or {}).items()):
        meta = pkg.get("metadata") or {}
        name = pick_localized(meta.get("name"), pkg_id)
        summary = pick_localized(meta.get("summary"), "")
        versions = list((pkg.get("versions") or {}).values())
        versions.sort(key=lambda v: int((v.get("manifest") or {}).get("versionCode", 0)), reverse=True)
        latest = versions[0] if versions else {}
        manifest = latest.get("manifest") or {}
        ver_name = str(manifest.get("versionName") or "")
        ver_code = str(manifest.get("versionCode") or "")
        apk_rel = str((latest.get("file") or {}).get("name") or "").lstrip("/")
        apk_link = f"{repo_url}/{apk_rel}" if apk_rel else ""

        apk_html = (
            f'<a class="btn-secondary" href="{html.escape(apk_link)}">Download APK</a>'
            if apk_link
            else ""
        )
        ver_html = (
            f'<span class="meta">Version {html.escape(ver_name)} ({html.escape(ver_code)})</span>'
            if ver_name
            else ""
        )
        app_cards.append(
            f"""
            <article class="card">
              <div>
                <h3>{html.escape(name)}</h3>
                <p class="summary">{html.escape(summary)}</p>
                <p class="pkg"><code>{html.escape(pkg_id)}</code> {ver_html}</p>
              </div>
              {apk_html}
            </article>
            """
        )

    fingerprint_block = (
        f"""
        <div class="field">
          <div class="label">SHA-256 Fingerprint</div>
          <code class="mono break">{html.escape(fingerprint)}</code>
        </div>
        """
        if fingerprint
        else ""
    )

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(repo_name)} — F-Droid Repository</title>
  <meta name="description" content="{html.escape(repo_desc)}" />
  <style>
    :root {{
      color-scheme: light dark;
      --bg: #f6fbf9;
      --surface: #ffffff;
      --border: #e5e7eb;
      --text: #111827;
      --muted: #4b5563;
      --accent: #008b5b;
      --accent-hover: #006f4a;
      --accent-soft: #f0f9f7;
    }}
    @media (prefers-color-scheme: dark) {{
      :root {{
        --bg: #111827;
        --surface: #1f2937;
        --border: #374151;
        --text: #f9fafb;
        --muted: #d1d5db;
        --accent: #008b5b;
        --accent-hover: #006f4a;
        --accent-soft: #0f2920;
      }}
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.6;
    }}
    main {{ max-width: 720px; margin: 0 auto; padding: 2.5rem 1.25rem 4rem; }}
    h1 {{ font-size: clamp(1.75rem, 4vw, 2.25rem); margin: 0 0 0.5rem; }}
    h2 {{ font-size: 1.25rem; margin: 2.25rem 0 0.75rem; }}
    h3 {{ font-size: 1.1rem; margin: 0 0 0.25rem; }}
    .lead {{ color: var(--muted); margin: 0 0 1.5rem; }}
    .panel {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 1rem;
      padding: 1.25rem;
    }}
    .field + .field {{ margin-top: 1rem; padding-top: 1rem; border-top: 1px solid var(--border); }}
    .label {{ font-size: 0.8rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); margin-bottom: 0.35rem; }}
    .url-row {{ display: flex; flex-wrap: wrap; gap: 0.5rem; align-items: center; }}
    code {{ font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 0.9rem; }}
    .mono {{
      display: block;
      background: var(--accent-soft);
      border: 1px solid var(--border);
      border-radius: 0.625rem;
      padding: 0.6rem 0.75rem;
      flex: 1 1 240px;
      min-width: 0;
      overflow-x: auto;
    }}
    .break {{ word-break: break-word; }}
    .actions {{ display: flex; flex-wrap: wrap; gap: 0.75rem; margin-top: 1.25rem; }}
    .btn-primary, .btn-secondary {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      padding: 0.65rem 1.1rem;
      border-radius: 0.625rem;
      font-weight: 600;
      font-size: 0.95rem;
      text-decoration: none;
      cursor: pointer;
      border: 1px solid transparent;
    }}
    .btn-primary {{ background: var(--accent); color: #fff; }}
    .btn-primary:hover {{ background: var(--accent-hover); }}
    .btn-secondary {{ background: var(--surface); color: var(--accent); border-color: var(--border); }}
    .btn-secondary:hover {{ border-color: var(--accent); background: var(--accent-soft); }}
    .card {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 1rem;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 1rem;
      padding: 1.1rem 1.25rem;
      margin-bottom: 0.75rem;
    }}
    .summary {{ margin: 0 0 0.35rem; color: var(--muted); font-size: 0.95rem; }}
    .pkg {{ margin: 0; font-size: 0.85rem; color: var(--muted); display: flex; flex-wrap: wrap; gap: 0.75rem; }}
    footer {{ margin-top: 2.5rem; font-size: 0.85rem; color: var(--muted); }}
    footer a {{ color: var(--accent); text-decoration: none; }}
    footer a:hover {{ text-decoration: underline; }}
  </style>
</head>
<body>
  <main>
    <h1>{html.escape(repo_name)} F-Droid Repository</h1>
    <p class="lead">{html.escape(repo_desc)}</p>

    <section class="panel" aria-label="Repository details">
      <div class="field">
        <div class="label">Repository URL</div>
        <div class="url-row">
          <code id="repo-url" class="mono">{html.escape(repo_url)}</code>
          <button type="button" id="copy-btn" class="btn-secondary">Copy</button>
        </div>
      </div>
      {fingerprint_block}
      <div class="actions">
        <a class="btn-primary" href="{html.escape(fdroid_uri)}">Add to F-Droid</a>
        <a class="btn-secondary" href="https://quran.alfaazplus.com/">QuranApp Website</a>
      </div>
    </section>

    <h2>Included Apps</h2>
    {"".join(app_cards) or '<p class="lead">No apps published yet.</p>'}

    <footer>
      Automatically built from official GitHub Releases via
      <a href="https://github.com/AlfaazPlus/fdroid" rel="noopener">AlfaazPlus/fdroid</a>.
    </footer>
  </main>

  <script>
    (function () {{
      var btn = document.getElementById("copy-btn");
      var url = document.getElementById("repo-url");
      if (!btn || !url || !navigator.clipboard) return;
      btn.addEventListener("click", function () {{
        navigator.clipboard.writeText(url.textContent || "").then(function () {{
          btn.textContent = "Copied";
          setTimeout(function () {{ btn.textContent = "Copy"; }}, 1800);
        }});
      }});
    }})();
  </script>
</body>
</html>
"""
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(page, encoding="utf-8")
    print(f"Generated landing page at {OUT_FILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
