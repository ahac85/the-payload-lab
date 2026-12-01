
import json
import urllib.request
from urllib.parse import urlparse

FILE = "payloads.json"


def get_latest_release(repo_url, asset_name):
    parts = urlparse(repo_url).path.strip("/").split("/")

    if len(parts) < 2:
        return None

    owner, repo = parts[0], parts[1].removesuffix(".git")

    api = (
        f"https://api.github.com/repos/"
        f"{owner}/{repo}/releases?per_page=100"
    )

    request = urllib.request.Request(
        api,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "Payload-Lab-Updater"
        }
    )

    with urllib.request.urlopen(request, timeout=20) as response:
        releases = json.loads(response.read())

    # Stable releases only. Ignore drafts and pre-releases.
    releases = [
        release for release in releases
        if not release.get("draft")
        and not release.get("prerelease")
        and release.get("published_at")
        and any(
            asset["name"] == asset_name
            for asset in release.get("assets", [])
        )
    ]

    if not releases:
        return None

    return max(
        releases,
        key=lambda release: release["published_at"]
    )


def main():
    with open(FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    changed = False

    for payload in data.get("payloads", []):
        try:
            source = payload.get("source", "")
            download_url = payload.get("url", "")

            asset_name = urlparse(download_url).path.split("/")[-1]

            release = get_latest_release(source, asset_name)

            if not release:
                print(f"No stable release found: {payload['name']}")
                continue

            new_version = release["tag_name"]
            new_date = release["published_at"][:10]

            # Update version.
            if payload.get("version") != new_version:
                payload["version"] = new_version
                changed = True

            # Update release date.
            if payload.get("last_update") != new_date:
                payload["last_update"] = new_date
                changed = True

            # Generate versioned installation filename.
            extension = "." + asset_name.rsplit(".", 1)[-1]

            versioned_filename = (
                f"{payload.get('id', 'payload')}-"
                f"{new_version}{extension}"
            )

            if payload.get("filename") != versioned_filename:
                payload["filename"] = versioned_filename
                changed = True

            print(
                f"{payload['name']}: {new_version} "
                f"({versioned_filename})"
            )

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
