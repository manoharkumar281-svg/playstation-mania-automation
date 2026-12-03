"""Create one-time read-only YouTube OAuth credentials for GitHub Actions.

Run locally after downloading an OAuth Desktop client JSON from your personal
Google Cloud project. The emitted JSON is a credential: store it only as the
GOOGLE_USER_OAUTH_JSON GitHub Actions secret, then remove local copies.
"""
from __future__ import annotations

import json
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/youtube.readonly"]


def main() -> None:
    client_file = Path("client_secret.json")
    if not client_file.is_file():
        raise SystemExit("Place the downloaded Desktop OAuth client file beside this script as client_secret.json")

    flow = InstalledAppFlow.from_client_secrets_file(str(client_file), SCOPES)
    credentials = flow.run_local_server(port=0, access_type="offline", prompt="consent")
    payload = json.loads(credentials.to_json())
    if not payload.get("refresh_token"):
        raise SystemExit("Google returned no refresh token. Revoke this app's access and repeat consent once.")

    print("\nCopy the JSON block below directly into the GitHub secret GOOGLE_USER_OAUTH_JSON.")
    print("Do not commit it, paste it into a chat, or keep a local copy after saving the secret.\n")
    print(json.dumps(payload, separators=(",", ":")))


if __name__ == "__main__":
    main()

