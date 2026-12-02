import json
import re
import urllib.request
from urllib.parse import urlparse

FILE = "payloads.json"

# Releases whose notes/title explicitly identify them as beta/pre-release
# are excluded, even when GitHub's API incorrectly sets prerelease=false.
BETA_MARKERS = re.compile(
    r"\\b(beta|pre[- ]?release|preview|nightly|alpha|release candidate|\\brc\\d*)\\b",
    re.IGNORECASE
)


def get_latest_release(repo_url, asset_name=None, asset_prefix=None, asset_suffix=None,
                       stable_tags=None):
    parts = urlparse(repo_url).path.strip("/").split("/")
    if len(parts) < 2:
        return None, None

    owner, repo = parts[0], parts[1].removesuffix(".git")
    api = f"https://api.github.com/repos/{owner}/{repo}/releases?per_page=100"
    request = urllib.request.Request(
        api,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "Payload-Lab-Updater"
        }
    )

    with urllib.request.urlopen(request, timeout=20) as response:
        releases = json.loads(response.read())

    stable_tags = set(stable_tags or [])
    candidates = []
    for release in releases:
        if release.get("draft") or release.get("prerelease") or not release.get("published_at"):
            continue

        tag = release.get("tag_name", "")
        release_text = " ".join((
            release.get("name") or "",
            tag,
            release.get("body") or ""
        ))

        # An explicitly approved stable tag can be retained even if the
        # project's release notes use "beta" in historical wording.
        explicitly_approved = tag in stable_tags
        if not explicitly_approved and BETA_MARKERS.search(release_text):
            print(f"Skipping beta/pre-release: {tag}")
            continue

        for asset in release.get("assets", []):
            name = asset.get("name", "")
            matches = (
                name == asset_name if asset_name else
                name.startswith(asset_prefix or "") and name.endswith(asset_suffix or "")
            )
            if matches:
                candidates.append((release, asset))
                break

    if not candidates:
        return None, None

    return max(candidates, key=lambda item: item[0]["published_at"])


def main():
    with open(FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    changed = False

    for payload in data.get("payloads", []):
        try:
            source = payload.get("source", "")
            asset_name = payload.get("asset_name")
            asset_prefix = payload.get("asset_prefix")
            asset_suffix = payload.get("asset_suffix")
            stable_tags = payload.get("stable_tags", [])

            if not asset_name and not asset_prefix:
                asset_name = urlparse(payload.get("url", "")).path.split("/")[-1]

            release, asset = get_latest_release(
                source, asset_name, asset_prefix, asset_suffix, stable_tags
            )

            if not release:
                print(f"No eligible stable release asset found: {payload['name']}; keeping current entry.")
                continue

            new_version = release["tag_name"]
            new_date = release["published_at"][:10]
            new_asset_name = asset["name"]
            new_url = asset["browser_download_url"]

            for key, value in (
                ("version", new_version),
                ("last_update", new_date),
                ("url", new_url),
                ("filename", new_asset_name),
            ):
                if payload.get(key) != value:
                    payload[key] = value
                    changed = True

            if asset_prefix and payload.get("asset_name") is not None:
                payload.pop("asset_name", None)
                changed = True

            print(f"{payload['name']}: {new_version} ({new_asset_name})")

        except Exception as error:
            print(f"Failed to update {payload.get('name')}: {error}")
            raise

    if changed:
        with open(FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.write("\\n")
        print("Payload catalogue updated.")
    else:
        print("No changes needed.")


if __name__ == "__main__":
    main()
