"""Upload and publish/schedule one Facebook Page Reel via resumable upload."""
from __future__ import annotations
import argparse, json, os, time
from datetime import datetime, timezone
from pathlib import Path
import requests

GRAPH_VERSION=os.environ.get("META_GRAPH_VERSION","v27.0")
GRAPH=f"https://graph.facebook.com/{GRAPH_VERSION}"

def check(response):
    if not response.ok:
        # Avoid printing response bodies, which can include IDs or request details.
        raise RuntimeError(f"Meta request failed (HTTP {response.status_code})")
    return response.json()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest",required=True)
    parser.add_argument("--index",type=int,default=0)
    args=parser.parse_args()
    token=os.environ.get("META_PAGE_ACCESS_TOKEN","").strip()
    page_id=os.environ.get("META_PAGE_ID","").strip()
    if not token or not page_id: raise SystemExit("Set META_PAGE_ACCESS_TOKEN and META_PAGE_ID in Actions secrets")
    manifest_path=Path(args.manifest).resolve()
    data=json.loads(manifest_path.read_text(encoding="utf-8"))
    items=data.get("facebook_reels",[])
    if not 0<=args.index<len(items): raise SystemExit("manifest index is out of range")
    item=items[args.index]
    video=Path(item["file"]).resolve()
    if not video.is_file(): raise SystemExit("video file does not exist")
    title=str(item.get("title","PlayStation Mania gameplay"))[:255]
    description=str(item.get("description",title))[:2200]
    publish_at=item.get("publish_at")
    scheduled_time=None
    if publish_at:
        moment=datetime.fromisoformat(str(publish_at).replace("Z","+00:00"))
        if moment.tzinfo is None: raise SystemExit("publish_at must include a timezone")
        if moment.astimezone(timezone.utc)<=datetime.now(timezone.utc): raise SystemExit("publish_at must be in the future")
        scheduled_time=int(moment.timestamp())

    file_size=video.stat().st_size
    with requests.Session() as session:
        start=check(session.post(f"{GRAPH}/{page_id}/video_reels",data={"upload_phase":"start","access_token":token},timeout=60))
        video_id=str(start.get("video_id",""))
        upload_url=start.get("upload_url")
        if not video_id or not upload_url: raise RuntimeError("Meta did not return an upload session")
        offset=0
        with video.open("rb") as stream:
            while offset<file_size:
                chunk=stream.read(8*1024*1024)
                response=session.post(
                    upload_url,
                    headers={"Authorization":f"OAuth {token}","offset":str(offset),"file_size":str(file_size),"Content-Type":"application/octet-stream"},
                    data=chunk,timeout=180,
                )
                result=check(response)
                next_offset=int(result.get("start_offset",offset+len(chunk)))
                if next_offset<=offset: raise RuntimeError("Meta upload did not advance")
                offset=next_offset
        finish={"upload_phase":"finish","video_id":video_id,"video_state":"SCHEDULED" if scheduled_time else "PUBLISHED","title":title,"description":description,"access_token":token}
        if scheduled_time is not None: finish["scheduled_publish_time"]=scheduled_time
        published=check(session.post(f"{GRAPH}/{page_id}/video_reels",data=finish,timeout=60))
    item["meta_video_id"]=published.get("video_id",video_id)
    item["meta_post_id"]=published.get("post_id","")
    item["published_at_epoch"]=scheduled_time or int(time.time())
    manifest_path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
    print("Facebook Reel uploaded and " + ("scheduled." if scheduled_time else "published."))

if __name__=="__main__": main()

