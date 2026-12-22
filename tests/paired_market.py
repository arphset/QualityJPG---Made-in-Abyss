"""Paired sensitivity checks on 40 holdout photos, in memory only."""
import csv
from pathlib import Path
import cv2
import httpx
import numpy as np

rng = np.random.default_rng(42)
with httpx.Client(base_url="http://ml:8080", timeout=29, trust_env=False) as client:
    def score(data):
        response = client.post("/analysis", content=data)
        response.raise_for_status()
        return response.json()["quality_score"]["score"]

    with open("/dataset/paired.csv", "w", newline="") as out:
        writer = csv.writer(out, delimiter=";")
        writer.writerow(["file", "base", "blur", "dark", "jpeg", "noise"])
        for i in range(61, 101):
            file = Path(f"/dataset/photos/{i:03}.jpg")
            image = cv2.imread(str(file), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
            blurred = cv2.GaussianBlur(image, (0, 0), 3)
            dark = (image * 0.3).astype(np.uint8)
            noisy = np.clip(image + rng.normal(0, 18, image.shape), 0, 255).astype(np.uint8)
            jpeg = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 10])[1].tobytes()
            def png(im):
                return cv2.imencode(".png", im)[1].tobytes()
            writer.writerow([file.name, score(png(image)), score(png(blurred)), score(png(dark)), score(jpeg), score(png(noisy))])
            out.flush()
