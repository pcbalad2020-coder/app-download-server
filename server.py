import os, time, uuid, glob
import yt_dlp
from fastapi import FastAPI, Header, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

API_KEY = os.environ.get("API_KEY", "")
DIR = "/tmp/files"
os.makedirs(DIR, exist_ok=True)
app = FastAPI()
app.mount("/files", StaticFiles(directory=DIR), name="files")

class Req(BaseModel):
    url: str

def cleanup():
    now = time.time()
    for f in glob.glob(f"{DIR}/*"):
        try:
            if now - os.path.getmtime(f) > 1800:
                os.remove(f)
        except OSError:
            pass

@app.get("/")
def health():
    return {"ok": True}

@app.post("/dl")
def dl(req: Req, authorization: str = Header(default="")):
    if API_KEY and authorization != f"Bearer {API_KEY}":
        raise HTTPException(401, "unauthorized")
    cleanup()
    is_yt = "youtube.com" in req.url or "youtu.be" in req.url

    if not is_yt:
        try:
            with yt_dlp.YoutubeDL({"quiet": True, "noplaylist": True,
                                   "format": "b[ext=mp4]/b"}) as ydl:
                info = ydl.extract_info(req.url, download=False)
            if (info.get("url") and info.get("protocol") in ("https", "http")
                    and info.get("vcodec") != "none" and info.get("acodec") != "none"):
                return {"url": info["url"], "title": info.get("title", "video"),
                        "ext": info.get("ext", "mp4"), "referer": req.url}
        except Exception:
            pass

    uid = uuid.uuid4().hex[:10]
    opts = {
        "outtmpl": f"{DIR}/{uid}.%(ext)s",
        "format": "b[ext=mp4][height<=720]/bv*[height<=720][ext=mp4]+ba[ext=m4a]/b",
        "merge_output_format": "mp4",
        "noplaylist": True,
        "quiet": True,
    }
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(req.url, download=True)
    except Exception as e:
        raise HTTPException(400, str(e)[:200])
    name = next((f for f in os.listdir(DIR) if f.startswith(uid)), None)
    if not name:
        raise HTTPException(500, "failed")
    return {"url": f"/files/{name}", "title": info.get("title", "video"),
            "ext": name.rsplit(".", 1)[-1]}
