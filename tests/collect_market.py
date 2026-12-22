"""Run from repository root with requests and Pillow. Local dataset only."""
import hashlib
import io
import json
import random
from pathlib import Path
import requests
from PIL import Image

root = Path("dataset")
(root / "photos").mkdir(parents=True, exist_ok=True)
manifest = root / "pool.json"
if not manifest.exists():
    response = requests.get("https://api.kufar.by/search-api/v2/search/rendered-paginated?size=200", timeout=20)
    response.raise_for_status()
    pool = [(a["ad_id"], i["path"]) for a in response.json()["ads"]
            for i in a.get("images", [])[:1] if i.get("media_storage") == "rms"]
    random.Random(20261221).shuffle(pool)
    manifest.write_text(json.dumps(pool))
rows = []
seen = set()
for ad, path in json.loads(manifest.read_text()):
    if ad in seen:
        continue
    url = "https://rms.kufar.by/v1/gallery/" + path
    target = root / "photos" / f"{len(rows)+1:03}.jpg"
    try:
        if target.exists():
            raise SystemExit("Use an empty photos directory")
        response = requests.get(url, timeout=12)
        response.raise_for_status()
        data = response.content
        with Image.open(io.BytesIO(data)) as im:
            if im.format != "JPEG":
                continue
            im.load()
            digest = hashlib.sha256(im.convert("RGB").tobytes()).hexdigest()
    except (requests.RequestException, OSError):
        continue
    if digest in seen:
        continue
    seen.update([ad, digest])
    target.write_bytes(data)
    rows.append(dict(file=target.name, ad=f"https://www.kufar.by/item/{ad}", url=url,
                     sha256=hashlib.sha256(data).hexdigest()))
    (root / "manifest.json").write_text(json.dumps(rows, indent=2))
    if len(rows) == 100:
        break
print(len(rows))
if len(rows) != 100:
    raise SystemExit("Not enough unique JPEG photos")
