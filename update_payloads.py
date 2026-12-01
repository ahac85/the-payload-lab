import json
import urllib.request
from urllib.parse import urlparse

FILE = "payloads.json"


def get_latest_release(repo_url, asset_name):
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

    # Stable releases only; require the exact ELF asset.
    candidates = []
    for release in releases:
        if release.get("draft") or release.get("prerelease") or not release.get("published_at"):
            continue
        for asset in release.get("assets", []):
            if asset.get("name") == asset_name:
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

            if not asset_name:
                asset_name = urlparse(payload.get("url", "")).path.split("/")[-1]

            release, asset = get_latest_release(source, asset_name)

            if not release:
                print(f"No stable release with asset '{asset_name}': {payload['name']}")
                continue

            new_version = release["tag_name"]
            new_date = release["published_at"][:10]
            new_url = asset["browser_download_url"]

            if payload.get("version") != new_version:
                payload["version"] = new_version
                changed = True

            if payload.get("last_update") != new_date:
                payload["last_update"] = new_date
                changed = True

            # Follow the exact asset URL from the latest stable release.
            if payload.get("url") != new_url:
                payload["url"] = new_url
                changed = True

            # Keep the catalogue filename aligned with the actual release asset.
            if payload.get("filename") != asset_name:
                payload["filename"] = asset_name
                changed = True

            print(f"{payload['name']}: {new_version} ({asset_name})")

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
