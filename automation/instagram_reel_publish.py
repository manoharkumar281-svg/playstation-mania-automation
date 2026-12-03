"""Resumable local-file upload and publishing for Instagram Reels."""
from __future__ import annotations
import argparse, json, os, time
from pathlib import Path
import requests

VERSION=os.environ.get("META_GRAPH_VERSION","v27.0")
BASE=f"https://graph.facebook.com/{VERSION}"

def checked(response):
    if not response.ok: raise RuntimeError(f"Meta Instagram request failed (HTTP {response.status_code})")
    return response.json()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest",required=True)
    p.add_argument("--index",type=int,default=0)
    p.add_argument("--account",required=True,choices=["english","telugu"])
    args=p.parse_args()
    suffix="ENGLISH" if args.account=="english" else "TELUGU"
    user_id=os.environ.get(f"META_IG_{suffix}_USER_ID","").strip()
    token=os.environ.get(f"META_IG_{suffix}_ACCESS_TOKEN","").strip()
    if not user_id or not token: raise SystemExit(f"Configure META_IG_{suffix}_USER_ID and META_IG_{suffix}_ACCESS_TOKEN secrets")
    path=Path(args.manifest).resolve()
    manifest=json.loads(path.read_text(encoding="utf-8"))
    posts=manifest.get("instagram_reels",[])
    if not 0<=args.index<len(posts): raise SystemExit("manifest index out of range")
    item=posts[args.index]
    video=Path(item["file"]).resolve()
    if not video.is_file(): raise SystemExit("Reel file not found")
    size=video.stat().st_size
    if size>1_000_000_000: raise SystemExit("Instagram Reels API maximum is 1 GB")
    caption=str(item.get("caption", ""))[:2200]
    with requests.Session() as session:
        container=checked(session.post(
            f"{BASE}/{user_id}/media",
            data={"media_type":"REELS","upload_type":"resumable","caption":caption,"share_to_feed":"true","access_token":token},
            timeout=60,
        ))
        container_id=str(container.get("id",""))
        upload_uri=container.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{VERSION}/{container_id}"
        if not container_id: raise RuntimeError("Meta returned no Instagram media container ID")
        offset=0
        with video.open("rb") as stream:
            while offset<size:
                chunk=stream.read(8*1024*1024)
                response=session.post(upload_uri,headers={"Authorization":f"OAuth {token}","offset":str(offset),"file_size":str(size),"Content-Type":"application/octet-stream"},data=chunk,timeout=180)
                result=checked(response)
                next_offset=int(result.get("start_offset",offset+len(chunk)))
                if next_offset<=offset: raise RuntimeError("Instagram upload did not advance")
                offset=next_offset
        state=""
        deadline=time.monotonic()+90
        while time.monotonic()<deadline:
            status=checked(session.get(f"{BASE}/{container_id}",params={"fields":"status_code","access_token":token},timeout=30))
            state=str(status.get("status_code",""))
            if state=="FINISHED": break
            if state in {"ERROR","EXPIRED"}: raise RuntimeError(f"Instagram container state {state}")
            time.sleep(5)
        if state!="FINISHED": raise RuntimeError("Instagram processing did not finish within 90 seconds")
        published=checked(session.post(f"{BASE}/{user_id}/media_publish",data={"creation_id":container_id,"access_token":token},timeout=60))
    item.setdefault("published",{})[args.account]={"media_id":published.get("id",""),"container_id":container_id,"status":"PUBLISHED"}
    path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    print(f"Instagram Reel published to the {args.account} account.")

if __name__=="__main__": main()

