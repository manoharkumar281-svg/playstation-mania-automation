"""Generate a one-time YouTube upload/scheduling refresh token."""
from __future__ import annotations
import json
from pathlib import Path
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPE = ["https://www.googleapis.com/auth/youtube.upload"]

def main():
    path = Path("client_secret.json")
    if not path.is_file():
        raise SystemExit("Place your personal Google OAuth Desktop client JSON here as client_secret.json")
    flow = InstalledAppFlow.from_client_secrets_file(str(path), SCOPE)
    credentials = flow.run_local_server(port=0, access_type="offline", prompt="consent")
    payload = json.loads(credentials.to_json())
    if not payload.get("refresh_token"):
        raise SystemExit("No refresh token returned; revoke app access and repeat consent once.")
    print("Copy this JSON into GitHub secret GOOGLE_USER_OAUTH_JSON. Never commit it:")
    print(json.dumps(payload, separators=(",", ":")))

if __name__ == "__main__":
    main()

