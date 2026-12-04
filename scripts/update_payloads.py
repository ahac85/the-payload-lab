import json
import os
import re
import urllib.request
from datetime import datetime, timezone

MANIFEST = "payloads.json"

# Each entry is matched to the exact PS5 ELF asset, not companion files.
SOURCES = {
    "vi-patch": ("ZiZc3/VI-Patch", "vi-patch.elf"),
    "kstuff-ng-stable": ("EchoStretch/kstuff-ng", "kstuff.elf"),
    "ps5-cleanup": ("xXBneutzerNameXx/PS5-Cleanup", "ps5cleanup_*.elf"),
    "vicetuner": ("HSgod/ps5-fpsunlocker-gta6", "ViceTuner_v*.elf"),
    "ps-patch-system": ("illusionyy/ps-patch-system", "patch-bundle-loader-prospero.elf"),
    "ps5upload": ("phantomptr/ps5upload", "ps5upload-*.elf"),
    "garlic-savemgr": ("earthonion/garlic-savemgr", "garlic-savemgr.elf"),
    "pldmgr": ("itsPLK/ps5-payload-manager", "pldmgr_*.elf"),
    "ps5-webkit-autoloader": ("itsPLK/ps5-webkit-autoloader", "webkit-autoloader-installer_*.elf"),
    "cheatrunner": ("notmaj0r/CheatRunner", "CheatRunner.elf"),
    "nanodns": ("niakw/nanoDNS-Encore", "nanodns.elf"),
    "ps5-dump-forge": ("quer3q/ps5-dump-forge", "ps5-dump-forge-*-ps5.elf"),
    "disk-space-analyzer": ("igorwojda/ps5-disk-space-analyzer", "disk-space-analyzer-v*.elf"),
    "ps5-tailscale-neokuze": ("neokuze/ps5-tailscale", "tailscale-*.elf"),
    "ps4mount": ("gasb07/ps4mount", "ps4mount.elf"),
    "ftpsrv-drakmor": ("drakmor/ftpsrv", "ftpsrv-ps5.elf"),
    "zftpd": ("seregonwar/zftpd", "zftpd-ps5-v*.elf"),
    "ps5-fpkg-restore": ("thanhsondev/PS5-FPKG-RESTORE", "PS5_FPKG_RESTORE.elf"),
    "ps5-web-file-manager": ("owendswang/ps5-web-file-manager", "web-file-mgr-v*.elf"),
    "ps5-account-tools": ("MangoScango/ps5-account-tools", "ps5-account-tools-v*.elf"),
    "shadowmountplus": ("drakmor/ShadowMountPlus", "shadowmountplus.elf"),
}

def get_json(url):
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "The-Payload-Lab-Updater"},
    )
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)

def matches(pattern, filename):
    if "*" not in pattern:
        return filename == pattern
    return re.fullmatch(re.escape(pattern).replace(r"\*", r".*"), filename) is not None

with open(MANIFEST, "r", encoding="utf-8") as handle:
    catalog = json.load(handle)

changed = False
for payload in catalog.get("payloads", []):
    config = SOURCES.get(payload.get("id"))
    if not config:
        continue

    repo, asset_pattern = config
    release = get_json(f"https://api.github.com/repos/{repo}/releases/latest")
    if release.get("draft") or release.get("prerelease"):
        print(f"Skipping non-stable release for {payload['id']}")
        continue

    assets = release.get("assets", [])
    asset = next((item for item in assets if matches(asset_pattern, item.get("name", ""))), None)
    if not asset:
        print(f"No matching ELF asset for {payload['id']} at {release.get('tag_name')}; leaving unchanged")
        continue

    tag = release["tag_name"]
    url = asset["browser_download_url"]
    filename = asset["name"]
    published = (release.get("published_at") or release.get("created_at") or "")[:10]
    updates = {
        "version": tag,
        "url": url,
        "filename": filename,
        "asset_name": filename,
        "last_update": published or datetime.now(timezone.utc).date().isoformat(),
        "details_url": release.get("html_url", payload.get("details_url", "")),
    }
    digest = asset.get("digest")
    if digest and digest.startswith("sha256:"):
        updates["checksum"] = digest.split(":", 1)[1]

    for key, value in updates.items():
        if value and payload.get(key) != value:
            payload[key] = value
            changed = True
    print(f"{payload['id']}: {tag} -> {filename}")


# Kstuff-NG beta channel: track GitHub releases explicitly marked as pre-releases.
# Keep this separate from the stable updater and the manually pinned v1.02 entry.
beta_releases = get_json("https://api.github.com/repos/EchoStretch/kstuff-ng/releases?per_page=100")
beta_release = next(
    (item for item in beta_releases if item.get("prerelease") and not item.get("draft")),
    None,
)
if beta_release:
    beta_asset = next(
        (item for item in beta_release.get("assets", []) if item.get("name") == "kstuff.elf"),
        None,
    )
    beta_digest = (beta_asset or {}).get("digest", "")
    if beta_asset and beta_digest.startswith("sha256:"):
        tag = beta_release["tag_name"]
        filename = beta_asset["name"]
        published = (beta_release.get("published_at") or beta_release.get("created_at") or "")[:10]
        beta_updates = {
            "id": "kstuff-ng-beta",
            "name": "Kstuff-NG (Beta)",
            "filename": filename,
            "asset_name": filename,
            "url": beta_asset["browser_download_url"],
            "source": "https://github.com/EchoStretch/kstuff-ng",
            "details_url": beta_release.get("html_url", ""),
            "author": "EchoStretch",
            "description": "PS5 Kstuff-NG beta-channel payload. Automatically tracks the newest GitHub release marked as a pre-release.",
            "version": tag,
            "category": "System",
            "last_update": published or datetime.now(timezone.utc).date().isoformat(),
            "checksum": beta_digest.split(":", 1)[1],
            "release_channel": "beta",
        }
        beta_entry = next(
            (item for item in catalog.get("payloads", []) if item.get("id") == "kstuff-ng-beta"),
            None,
        )
        if beta_entry is None:
            catalog.setdefault("payloads", []).append(beta_updates)
            changed = True
        else:
            for key, value in beta_updates.items():
                if beta_entry.get(key) != value:
                    beta_entry[key] = value
                    changed = True
        print(f"kstuff-ng-beta: {tag} -> {filename}")
    elif beta_asset:
        print(f"Kstuff-NG beta {beta_release.get('tag_name')} has no GitHub SHA-256 digest; leaving beta entry unchanged")
    else:
        print(f"No matching ELF asset for Kstuff-NG beta {beta_release.get('tag_name')}; leaving beta entry unchanged")
else:
    print("No Kstuff-NG GitHub pre-release found; beta entry will be added when one is published.")

if changed:
    with open(MANIFEST, "w", encoding="utf-8") as handle:
        json.dump(catalog, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
else:
    print("No catalog changes.")
