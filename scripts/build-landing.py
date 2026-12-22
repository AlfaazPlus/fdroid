#!/usr/bin/env python3
"""Generate a clean, minimal static landing page at site/index.html from index-v2.json."""

from __future__ import annotations

import datetime as dt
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


def generate_qr_svg(data: str) -> str:
    """Return an inline SVG QR code using qrencode if installed, else empty string."""
    try:
        svg = subprocess.check_output(
            ["qrencode", "-t", "SVG", "-m", "2", "--inline", "-o", "-", data],
            stderr=subprocess.DEVNULL,
            text=True,
        )
    except (FileNotFoundError, subprocess.CalledProcessError):
        return ""
    # Strip any XML declaration if present and enforce accessible sizing
    svg = re.sub(r"<\?xml[^>]*\?>", "", svg).strip()
    svg = svg.replace("<svg ", '<svg class="qr-svg" role="img" aria-label="QR code to add repository in F-Droid" ', 1)
    return svg


def pick_localized(value: object, fallback: str = "") -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return str(value.get("en-US") or next(iter(value.values()), fallback))
    return fallback


def pick_icon_rel(icon_obj: object) -> str:
    if not isinstance(icon_obj, dict):
        return ""
    entry = icon_obj.get("en-US") or next(iter(icon_obj.values()), None)
    if isinstance(entry, dict) and entry.get("name"):
        return str(entry["name"]).lstrip("/")
    return ""


def format_bytes(size: int) -> str:
    if size <= 0:
        return ""
    mb = size / (1024 * 1024)
    if mb >= 1:
        return f"{mb:.1f} MB"
    return f"{size / 1024:.0f} KB"


def format_timestamp(ms: object) -> str:
    try:
        ts = int(ms) / 1000.0
    except (TypeError, ValueError):
        return ""
    d = dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc)
    return d.strftime("%-d %b %Y")


def main() -> int:
    index = json.loads((REPO_DIR / "index-v2.json").read_text(encoding="utf-8"))
    repo_info = index.get("repo") or {}
    repo_url = str(repo_info.get("address") or "https://fdroid.alfaazplus.com/repo").rstrip("/")
    site_url = repo_url.removesuffix("/repo").rstrip("/") + "/"
    repo_name = pick_localized(repo_info.get("name"), "AlfaazPlus")
    repo_desc = pick_localized(
        repo_info.get("description"),
        "Official F-Droid repository for open-source Android apps by AlfaazPlus.",
    )
    updated_label = format_timestamp(repo_info.get("timestamp"))

    fingerprint = get_sha256_fingerprint(REPO_DIR / "entry.jar")
    fingerprint_compact = fingerprint.replace(" ", "")
    fdroid_uri = f"fdroidrepos://{repo_url.removeprefix('https://')}"
    if fingerprint_compact:
        fdroid_uri += f"?fingerprint={quote(fingerprint_compact)}"

    qr_svg = generate_qr_svg(fdroid_uri)
    repo_icon_url = f"{site_url}icon.png"

    app_cards = []
    for pkg_id, pkg in sorted((index.get("packages") or {}).items()):
        meta = pkg.get("metadata") or {}
        name = pick_localized(meta.get("name"), pkg_id)
        summary = pick_localized(meta.get("summary"), "")
        license_id = str(meta.get("license") or "")
        source_url = str(meta.get("sourceCode") or "")
        website_url = str(meta.get("webSite") or "")
        icon_rel = pick_icon_rel(meta.get("icon"))
        icon_url = f"./repo/{icon_rel}" if icon_rel else ""

        versions = list((pkg.get("versions") or {}).values())
        versions.sort(key=lambda v: int((v.get("manifest") or {}).get("versionCode", 0)), reverse=True)
        latest = versions[0] if versions else {}
        manifest = latest.get("manifest") or {}
        file_info = latest.get("file") or {}
        ver_name = str(manifest.get("versionName") or "")
        ver_code = str(manifest.get("versionCode") or "")
        apk_rel = str(file_info.get("name") or "").lstrip("/")
        apk_sha = str(file_info.get("sha256") or "").lower()
        apk_size = format_bytes(int(file_info.get("size") or 0))
        apk_link = f"{repo_url}/{apk_rel}" if apk_rel else ""

        meta_parts = []
        if ver_name:
            meta_parts.append(f"v{html.escape(ver_name)}")
        if apk_size:
            meta_parts.append(html.escape(apk_size))
        if license_id:
            meta_parts.append(html.escape(license_id))
        meta_line = " · ".join(meta_parts)

        icon_html = (
            f'<img src="{html.escape(icon_url)}" alt="{html.escape(name)} icon" width="48" height="48" class="app-icon" loading="lazy" />'
            if icon_url
            else '<div class="app-icon placeholder" aria-hidden="true"></div>'
        )

        links_html = []
        if website_url:
            links_html.append(f'<a href="{html.escape(website_url)}" rel="noopener">Website</a>')
        if source_url:
            links_html.append(f'<a href="{html.escape(source_url)}" rel="noopener">Source</a>')
        inline_links = ' <span aria-hidden="true">·</span> '.join(links_html)

        apk_btn = (
            f'<a class="btn-secondary app-dl" href="{html.escape(apk_link)}">Download APK</a>'
            if apk_link
            else ""
        )

        details_parts = []
        if ver_code:
            details_parts.append(f"<span>Package: <code>{html.escape(pkg_id)}</code> (versionCode {html.escape(ver_code)})</span>")
        else:
            details_parts.append(f"<span>Package: <code>{html.escape(pkg_id)}</code></span>")
        if apk_sha:
            details_parts.append(f'<span>APK SHA-256: <code class="break">{html.escape(apk_sha)}</code></span>')

        app_cards.append(
            f"""
            <article class="card">
              <div class="card-top">
                {icon_html}
                <div class="card-body">
                  <h3>{html.escape(name)}</h3>
                  <p class="summary">{html.escape(summary)}</p>
                  <p class="meta">{meta_line}{(' <span aria-hidden="true">·</span> ' + inline_links) if inline_links else ''}</p>
                </div>
                {apk_btn}
              </div>
              <details class="checksum">
                <summary>Package &amp; APK checksum</summary>
                <div class="checksum-body">
                  {"".join(details_parts)}
                </div>
              </details>
            </article>
            """
        )

    fingerprint_block = (
        f"""
        <div class="field">
          <div class="label">SHA-256 Fingerprint</div>
          <div class="row">
            <code id="repo-fp" class="mono break">{html.escape(fingerprint)}</code>
            <button type="button" class="btn-secondary copy-btn" data-copy-target="repo-fp">Copy</button>
          </div>
        </div>
        """
        if fingerprint
        else ""
    )

    qr_block = (
        f"""
        <div class="qr-box">
          {qr_svg}
          <p class="qr-caption">Scan with F-Droid</p>
        </div>
        """
        if qr_svg
        else ""
    )

    updated_html = (
        f'<p class="updated">Last updated {html.escape(updated_label)}</p>'
        if updated_label
        else ""
    )

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(repo_name)} — F-Droid Repository</title>
  <meta name="description" content="{html.escape(repo_desc)}" />
  <link rel="canonical" href="{html.escape(site_url)}" />
  <link rel="icon" href="./favicon.ico" sizes="any" />
  <link rel="icon" type="image/png" sizes="32x32" href="./favicon-32x32.png" />
  <link rel="icon" type="image/png" sizes="16x16" href="./favicon-16x16.png" />
  <link rel="apple-touch-icon" sizes="180x180" href="./apple-touch-icon.png" />
  <link rel="manifest" href="./site.webmanifest" />
  <meta property="og:type" content="website" />
  <meta property="og:site_name" content="{html.escape(repo_name)}" />
  <meta property="og:title" content="{html.escape(repo_name)} — F-Droid Repository" />
  <meta property="og:description" content="{html.escape(repo_desc)}" />
  <meta property="og:url" content="{html.escape(site_url)}" />
  <meta property="og:image" content="{html.escape(repo_icon_url)}" />
  <meta name="twitter:card" content="summary" />
  <meta name="twitter:title" content="{html.escape(repo_name)} — F-Droid Repository" />
  <meta name="twitter:description" content="{html.escape(repo_desc)}" />
  <meta name="twitter:image" content="{html.escape(repo_icon_url)}" />
  <meta name="theme-color" content="#008b5b" />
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
        --muted: #cbd5e1;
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
      line-height: 1.55;
    }}
    main {{ max-width: 760px; margin: 0 auto; padding: 2.25rem 1.25rem 3.5rem; }}
    .brand {{ display: flex; align-items: center; gap: 0.85rem; margin-bottom: 0.6rem; }}
    .brand-icon {{ width: 44px; height: 44px; border-radius: 0.75rem; border: 1px solid var(--border); background: var(--surface); flex-shrink: 0; }}
    h1 {{ font-size: clamp(1.55rem, 4vw, 2.05rem); margin: 0; line-height: 1.2; letter-spacing: -0.02em; }}
    h2 {{ font-size: 1.15rem; margin: 2rem 0 0.75rem; }}
    h3 {{ font-size: 1.05rem; margin: 0 0 0.15rem; }}
    .lead {{ color: var(--muted); margin: 0 0 0.35rem; }}
    .updated {{ color: var(--muted); font-size: 0.85rem; margin: 0 0 1.4rem; }}
    .panel {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 1rem;
      padding: 1.25rem;
    }}
    .repo-grid {{
      display: grid;
      grid-template-columns: 1fr auto;
      gap: 1.25rem;
      align-items: start;
    }}
    .repo-fields {{ min-width: 0; }}
    .field + .field {{ margin-top: 0.9rem; padding-top: 0.9rem; border-top: 1px solid var(--border); }}
    .label {{
      font-size: 0.75rem;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--muted);
      margin-bottom: 0.35rem;
    }}
    .row {{ display: flex; flex-wrap: wrap; gap: 0.5rem; align-items: stretch; }}
    code {{ font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 0.84rem; }}
    .mono {{
      display: block;
      background: var(--accent-soft);
      border: 1px solid var(--border);
      border-radius: 0.625rem;
      padding: 0.55rem 0.75rem;
      flex: 1 1 200px;
      min-width: 0;
      overflow-x: auto;
    }}
    .break {{ word-break: break-all; }}
    .qr-box {{
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 0.35rem;
      padding: 0.6rem;
      border: 1px solid var(--border);
      border-radius: 0.75rem;
      background: #ffffff;
    }}
    .qr-svg {{ width: 124px; height: 124px; display: block; }}
    .qr-caption {{ margin: 0; font-size: 0.75rem; color: #4b5563; }}
    .actions {{ display: flex; flex-wrap: wrap; gap: 0.65rem; margin-top: 1.15rem; align-items: center; }}
    .btn-primary, .btn-secondary {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      padding: 0.6rem 1rem;
      border-radius: 0.625rem;
      font-weight: 600;
      font-size: 0.9rem;
      text-decoration: none;
      cursor: pointer;
      border: 1px solid transparent;
      white-space: nowrap;
    }}
    .btn-primary {{ background: var(--accent); color: #fff; }}
    .btn-primary:hover {{ background: var(--accent-hover); }}
    .btn-secondary {{ background: var(--surface); color: var(--accent); border-color: var(--border); }}
    .btn-secondary:hover {{ border-color: var(--accent); background: var(--accent-soft); }}
    .status {{ font-size: 0.8rem; color: var(--accent); min-height: 1em; }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 1rem;
      padding: 1.1rem 1.25rem;
      margin-bottom: 0.75rem;
    }}
    .card-top {{
      display: flex;
      gap: 0.9rem;
      align-items: center;
    }}
    .app-icon {{
      width: 48px;
      height: 48px;
      border-radius: 0.75rem;
      border: 1px solid var(--border);
      flex-shrink: 0;
      object-fit: cover;
      background: var(--accent-soft);
    }}
    .card-body {{ flex: 1 1 auto; min-width: 0; }}
    .summary {{ margin: 0 0 0.25rem; color: var(--muted); font-size: 0.92rem; }}
    .meta {{ margin: 0; font-size: 0.82rem; color: var(--muted); }}
    .meta a {{ color: var(--accent); text-decoration: none; }}
    .meta a:hover {{ text-decoration: underline; }}
    .checksum {{
      margin-top: 0.8rem;
      padding-top: 0.65rem;
      border-top: 1px solid var(--border);
      font-size: 0.8rem;
      color: var(--muted);
    }}
    .checksum summary {{ cursor: pointer; font-weight: 500; user-select: none; }}
    .checksum-body {{
      margin-top: 0.45rem;
      display: flex;
      flex-direction: column;
      gap: 0.25rem;
    }}
    .notes {{
      margin: 0;
      padding-inline-start: 1.2rem;
      color: var(--muted);
      font-size: 0.9rem;
    }}
    .notes li + li {{ margin-top: 0.35rem; }}
    footer {{
      margin-top: 2.25rem;
      padding-top: 1.15rem;
      border-top: 1px solid var(--border);
      font-size: 0.82rem;
      color: var(--muted);
    }}
    footer a {{ color: var(--accent); text-decoration: none; }}
    footer a:hover {{ text-decoration: underline; }}
    @media (max-width: 640px) {{
      main {{ padding: 1.5rem 1rem 3rem; }}
      .repo-grid {{ grid-template-columns: 1fr; }}
      .qr-box {{ justify-self: start; }}
      .card-top {{ flex-wrap: wrap; }}
      .app-dl {{ width: 100%; }}
      .btn-primary, .copy-btn {{ flex: 1 1 auto; }}
    }}
  </style>
</head>
<body>
  <main>
    <div class="brand">
      <img src="./icon.png" alt="{html.escape(repo_name)} logo" width="44" height="44" class="brand-icon" />
      <h1>{html.escape(repo_name)} F-Droid Repository</h1>
    </div>
    <p class="lead">{html.escape(repo_desc)}</p>
    {updated_html}

    <section class="panel" aria-label="Repository details">
      <div class="repo-grid">
        <div class="repo-fields">
          <div class="field">
            <div class="label">Repository URL</div>
            <div class="row">
              <code id="repo-url" class="mono">{html.escape(repo_url)}</code>
              <button type="button" class="btn-secondary copy-btn" data-copy-target="repo-url">Copy</button>
            </div>
          </div>
          {fingerprint_block}
          <div class="actions">
            <a class="btn-primary" href="{html.escape(fdroid_uri)}">Add to F-Droid</a>
            <a class="btn-secondary" href="https://quran.alfaazplus.com/">QuranApp Website</a>
            <span id="copy-status" class="status" role="status" aria-live="polite"></span>
          </div>
        </div>
        {qr_block}
      </div>
    </section>

    <h2>Included Apps</h2>
    {"".join(app_cards) or '<p class="lead">No apps published yet.</p>'}

    <h2>Notes</h2>
    <ul class="notes">
      <li>Compatible with F-Droid, Droid-ify, and Neo Store.</li>
      <li>APKs are pulled from official GitHub Releases and verified against SHA-256 digests before indexing.</li>
      <li>Switching from Google Play may require reinstalling if Play App Signing is enabled.</li>
    </ul>

    <footer>
      Built automatically via
      <a href="https://github.com/AlfaazPlus/fdroid" rel="noopener">AlfaazPlus/fdroid</a>.
    </footer>
  </main>

  <script>
    (function () {{
      var status = document.getElementById("copy-status");
      function copyText(text, btn) {{
        var done = function () {{
          var prev = btn.textContent;
          btn.textContent = "Copied";
          if (status) status.textContent = "Copied to clipboard";
          setTimeout(function () {{
            btn.textContent = prev;
            if (status) status.textContent = "";
          }}, 1800);
        }};
        if (navigator.clipboard && navigator.clipboard.writeText) {{
          navigator.clipboard.writeText(text).then(done);
        }} else {{
          var ta = document.createElement("textarea");
          ta.value = text;
          ta.setAttribute("readonly", "");
          ta.style.position = "fixed";
          ta.style.opacity = "0";
          document.body.appendChild(ta);
          ta.select();
          try {{ document.execCommand("copy"); done(); }} catch (e) {{}}
          document.body.removeChild(ta);
        }}
      }}
      document.querySelectorAll(".copy-btn").forEach(function (btn) {{
        btn.addEventListener("click", function () {{
          var targetId = btn.getAttribute("data-copy-target");
          var el = targetId ? document.getElementById(targetId) : null;
          if (el) copyText((el.textContent || "").trim(), btn);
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
