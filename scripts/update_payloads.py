import hashlib
import json
import os
import re
import urllib.request
from datetime import datetime, timezone

MANIFEST = "payloads.json"

# Each entry is matched to the exact PS5 ELF asset, not companion files.
SOURCES = {
    "vi-patch": ("ZiZc3/VI-Patch", "vi-patch.elf"),
    "kstuff-ng": ("EchoStretch/kstuff-ng", "kstuff.elf"),
    "ps5-cleanup": ("xXBneutzerNameXx/PS5-Cleanup", "ps5cleanup_*.elf"),
    "ps-patch-system": ("illusionyy/ps-patch-system", "patch-bundle-loader-prospero.elf"),
    "ps5upload": ("phantomptr/ps5upload", "ps5upload-*.elf"),
    "garlic-savemgr": ("earthonion/garlic-savemgr", "garlic-savemgr.elf"),
    "pldmgr": ("itsPLK/ps5-payload-manager", "pldmgr_*.elf"),
    "ps5-webkit-autoloader": ("itsPLK/ps5-webkit-autoloader", "webkit-autoloader-installer_*.elf"),
    "cheatrunner": ("notmaj0r/CheatRunner", "CheatRunner.elf"),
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
    "nanodns-drakmor": ("drakmor/nanoDNS", "nanodns.elf"),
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
    # Recalculate SHA-256 whenever the release asset changes (or the
    # manifest has no checksum). Verify GitHub's digest too, when supplied.
    asset_digest = asset.get("digest")
    expected_digest = (
        asset_digest.split(":", 1)[1]
        if asset_digest and asset_digest.startswith("sha256:")
        else None
    )
    asset_changed = (
        payload.get("version") != tag
        or payload.get("url") != url
        or payload.get("filename") != filename
        or not payload.get("checksum")
    )
    if asset_changed:
        request = urllib.request.Request(
            url,
            headers={"User-Agent": "The-Payload-Lab-Updater"},
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            calculated_digest = hashlib.sha256(response.read()).hexdigest()
        if expected_digest and calculated_digest != expected_digest:
            raise ValueError(
                f"SHA-256 mismatch for {payload['id']}: "
                f"GitHub={expected_digest}, downloaded={calculated_digest}"
            )
        updates["checksum"] = calculated_digest
    elif expected_digest and payload.get("checksum") != expected_digest:
        updates["checksum"] = expected_digest

    for key, value in updates.items():
        if value and payload.get(key) != value:
            payload[key] = value
            changed = True
    print(f"{payload['id']}: {tag} -> {filename}")

if changed:
    with open(MANIFEST, "w", encoding="utf-8") as handle:
        json.dump(catalog, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
else:
    print("No catalog changes.")
