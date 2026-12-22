"""Additional candidates, never overwrite the first sample. Run from repository root."""
import hashlib
import io
import json
import random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import requests
from PIL import Image, ImageOps

root = Path("dataset")
folder = root / "candidates"
folder.mkdir(exist_ok=True)
pool = folder / "pool.json"
if not pool.exists():
    candidates = json.loads((root / "pool.json").read_text())[100:]
    additional = []
    for sort in ("lst.d", "prc.a"):
        r = requests.get("https://api.kufar.by/search-api/v2/search/rendered-paginated",
                         params=dict(size=200, sort=sort), timeout=20)
        if r.ok:
            additional.extend((a["ad_id"], img["path"]) for a in r.json()["ads"]
                              for img in a.get("images", [])[:1] if img.get("media_storage") == "rms")
        print(sort, r.status_code, len(additional), flush=True)
    random.Random(705).shuffle(additional)
    seen = {int(r["ad"].split("/")[-1]) for r in json.loads((root/"manifest.json").read_text())}
    unique = []
    for ad, path in candidates + additional:
        if ad not in seen:
            unique.append([ad, path])
            seen.add(ad)
    pool.write_text(json.dumps(unique))
pairs = json.loads(pool.read_text())
print("candidates", len(pairs), flush=True)


def fetch(pair):
    i, (ad, path) = pair
    target = folder / f"{i:03}.jpg"
    if target.exists():
        return
    try:
        r = requests.get("https://rms.kufar.by/v1/gallery/" + path, timeout=16)
        r.raise_for_status()
        with Image.open(io.BytesIO(r.content)) as im:
            if im.format != "JPEG":
                return
            im.load()
        target.write_bytes(r.content)
    except (OSError, requests.RequestException):
        return


with ThreadPoolExecutor(max_workers=4) as executor:
    list(executor.map(fetch, enumerate(pairs[:260], 1)))
print("saved", len(list(folder.glob("*.jpg"))))
