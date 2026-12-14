import json
import re
import urllib.request
from urllib.parse import urlparse

FILE = "payloads.json"

# Check only the release title and tag. Release notes may mention beta testing
# even when the published release itself is stable.
BETA_MARKERS = re.compile(
    r"\b(beta|pre[- ]?release|preview|nightly|alpha|release candidate|rc\d*)\b",
    re.IGNORECASE
)


def get_latest_release(repo_url, asset_name=None, asset_prefix=None, asset_suffix=None,
                       stable_tags=None):
    parts = urlparse(repo_url).path.strip("/").split("/")
    if len(parts) < 2:
        return None, None

    owner, repo = parts[0], parts[1].removesuffix(".git")
    host = urlparse(repo_url).netloc.lower()
    if host == "github.com":
        api = f"https://api.github.com/repos/{owner}/{repo}/releases?per_page=100"
        accept = "application/vnd.github+json"
    else:
        # Gitea-compatible release API. This keeps non-GitHub catalog entries
        # from being sent to api.github.com and supports their future releases.
        api = f"https://{host}/api/v1/repos/{owner}/{repo}/releases?limit=50"
        accept = "application/json"

    request = urllib.request.Request(
        api,
        headers={
            "Accept": accept,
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
        release_title = " ".join((
            release.get("name") or "",
            tag
        ))

        # Explicitly approved stable tags can be retained if their title
        # contains wording that would otherwise look like a pre-release.
        if tag not in stable_tags and BETA_MARKERS.search(release_title):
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
            digest = asset.get("digest") or asset.get("sha256")
            if digest and digest.lower().startswith("sha256:"):
                digest = digest.split(":", 1)[1]

            for key, value in (
                ("version", new_version),
                ("last_update", new_date),
                ("url", new_url),
                ("filename", new_asset_name),
            ):
                if payload.get(key) != value:
                    payload[key] = value
                    changed = True

            if digest and payload.get("checksum") != digest:
                payload["checksum"] = digest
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
            f.write("\n")
        print("Payload catalogue updated.")
    else:
        print("No changes needed.")


if __name__ == "__main__":
    main()
