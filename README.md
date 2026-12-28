# AlfaazPlus F-Droid Repository

Official F-Droid repository for free, open-source Android apps by [AlfaazPlus](https://alfaazplus.com/).

- **Repository URL:** `https://fdroid.alfaazplus.com/repo`
- **Landing page & SHA-256 fingerprint:** https://fdroid.alfaazplus.com/

## How to add to F-Droid

1. Open [fdroid.alfaazplus.com](https://fdroid.alfaazplus.com/) on your Android device and tap **Add to F-Droid**, **or**
2. Open the **F-Droid** app → **Settings → Repositories → +** and enter:
   ```text
   https://fdroid.alfaazplus.com/repo
   ```
3. Verify the **SHA-256 fingerprint** shown on [fdroid.alfaazplus.com](https://fdroid.alfaazplus.com/) matches the fingerprint displayed in F-Droid before saving.

## Included apps

| App | Package ID | License | Source |
| --- | --- | --- | --- |
| **QuranApp** | `com.quranapp.android` | GPL-3.0 | [AlfaazPlus/QuranApp](https://github.com/AlfaazPlus/QuranApp) |
| **SunnahApp** | `com.alfaazplus.sunnah` | GPL-3.0 | [AlfaazPlus/SunnahApp](https://github.com/AlfaazPlus/SunnahApp) |

## Trust & updates

- **Official signed APKs:** Every APK is fetched directly from official GitHub Releases and verified against GitHub's SHA-256 digest (when available) before indexing.
- **Same signing key:** APKs are signed with the same release key as our GitHub Releases and IzzyOnDroid, so you can update cleanly without losing data. *(Switching from Google Play may require reinstalling if Play App Signing is enabled.)*
- **Automated & transparent:** The repository index is built, signed, validated, and deployed automatically via public [GitHub Actions](.github/workflows/deploy.yml) using the official `fdroidserver` tool.
- **Up-to-date metadata:** Descriptions, icons, and screenshots are pulled directly from each app's `fastlane/metadata/android/` directory.
- **No tracking:** Zero ads, analytics, or proprietary trackers.

## Report an issue

- **Repository issues:** [Open an issue in this repo](https://github.com/AlfaazPlus/fdroid/issues)
- **QuranApp bugs & feature requests:** [AlfaazPlus/QuranApp/issues](https://github.com/AlfaazPlus/QuranApp/issues) · [quran.alfaazplus.com](https://quran.alfaazplus.com/)
- **SunnahApp bugs & feature requests:** [AlfaazPlus/SunnahApp/issues](https://github.com/AlfaazPlus/SunnahApp/issues) · [sunnah.alfaazplus.com](https://sunnah.alfaazplus.com/)
