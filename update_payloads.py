
import json
import urllib.request
from urllib.parse import urlparse

FILE = "payloads.json"


def get_latest_release(repo_url):
    parts = urlparse(repo_url).path.strip("/").split("/")

    if len(parts) < 2:
        return None

    owner, repo = parts[0], parts[1].removesuffix(".git")
    api = f"https://api.github.com/repos/{owner}/{repo}/releases/latest"

    request = urllib.request.Request(
        api,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "Payload-Lab-Updater"
        }
    )

    with urllib.request.urlopen(request, timeout=20) as response:
        return json.loads(response.read())


def main():
    with open(FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    changed = False

    for payload in data.get("payloads", []):
        source = payload.get("source", "")
        current_url = payload.get("url", "")

        try:
            release = get_latest_release(source)

            if not release:
                continue

            assets = release.get("assets", [])
            asset_name = urlparse(current_url).path.split("/")[-1]

            matching_asset = next(
                (a for a in assets if a["name"] == asset_name),
                None
            )

            if not matching_asset:
                print(
                    f"Asset not found for {payload['name']}: {asset_name}"
                )
                continue

            new_version = release["tag_name"]
            new_date = release.get("published_at", "")[:10]

            if payload.get("version") != new_version:
                payload["version"] = new_version
                payload["last_update"] = new_date
                changed = True

            # Create a versioned installation filename.
            versioned_filename = (
                f"{payload.get('id', 'payload')}-{new_version}"
                f"{'.elf' if asset_name.endswith('.elf') else '.bin'}"
            )

            if payload.get("filename") != versioned_filename:
                payload["filename"] = versioned_filename
                changed = True

            print(
                f"{payload['name']} is {new_version} "
                f"({versioned_filename})"
            )

        except Exception as error:
            print(f"Could not check {payload.get('name')}: {error}")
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
