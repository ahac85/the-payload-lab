
import json
import urllib.request
from urllib.parse import urlparse

FILE = "payloads.json"


def get_latest_release(repo_url):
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

    releases = [
        r for r in releases
        if not r.get("draft") and r.get("published_at")
    ]

    if not releases:
        return None

    return max(
        releases,
        key=lambda r: r["published_at"]
    )


def main():
    with open(FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    changed = False

    for payload in data.get("payloads", []):
        try:
            release = get_latest_release(payload.get("source", ""))

            if not release:
                print(f"No releases found: {payload['name']}")
                continue

            asset_name = urlparse(
                payload.get("url", "")
            ).path.split("/")[-1]

            assets = release.get("assets", [])

            matching_asset = next(
                (a for a in assets if a["name"] == asset_name),
                None
            )

            if not matching_asset:
                print(
                    f"Asset not found for {payload['name']}: "
                    f"{asset_name}"
                )
                continue

            new_version = release["tag_name"]
            new_date = release["published_at"][:10]

            if payload.get("version") != new_version:
                payload["version"] = new_version
                changed = True

            if payload.get("last_update") != new_date:
                payload["last_update"] = new_date
                changed = True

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
