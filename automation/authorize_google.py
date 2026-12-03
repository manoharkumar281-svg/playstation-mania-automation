"""Create one Google refresh token for the combined YouTube and Gmail scopes."""
from __future__ import annotations
import json
from pathlib import Path
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/gmail.send",
]

def main():
    client_file=Path("client_secret.json")
    if not client_file.is_file():
        raise SystemExit("Place your personal OAuth Desktop client file beside this script as client_secret.json")
    flow=InstalledAppFlow.from_client_secrets_file(str(client_file),SCOPES)
    credentials=flow.run_local_server(port=0,access_type="offline",prompt="consent")
    info=json.loads(credentials.to_json())
    if not info.get("refresh_token"):
        raise SystemExit("No refresh token returned. Revoke the app's access and complete consent once again.")
    print("Store this full JSON as the single GitHub secret GOOGLE_USER_OAUTH_JSON:")
    print(json.dumps(info,separators=(",",":")))

if __name__=="__main__": main()

