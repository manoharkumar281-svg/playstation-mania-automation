"""Authorize least-privilege Gmail send access for daily reports."""
import json
from pathlib import Path
from google_auth_oauthlib.flow import InstalledAppFlow
SCOPE=["https://www.googleapis.com/auth/gmail.send"]
def main():
    path=Path("client_secret.json")
    if not path.is_file(): raise SystemExit("Place OAuth Desktop client JSON here as client_secret.json")
    flow=InstalledAppFlow.from_client_secrets_file(str(path),SCOPE)
    creds=flow.run_local_server(port=0,access_type="offline",prompt="consent")
    data=json.loads(creds.to_json())
    if not data.get("refresh_token"): raise SystemExit("No refresh token returned; revoke access and consent again")
    print("Store this JSON only in GitHub secret GOOGLE_USER_OAUTH_JSON:")
    print(json.dumps(data,separators=(",",":")))
if __name__=="__main__": main()

