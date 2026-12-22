"""Reproduce the subject selection and store only coordinates for local explanations."""
import json
import sys
from pathlib import Path
import cv2

sys.path.insert(0, "/app/ML&CV_Module")
from main import _read_image, _work_copy
from filters.subject import find_subject
from filters.YOLO import detect_objects_yolo

root = Path("/dataset")
regions = {}
for i in range(1, 151):
    name = f"{i:03}.jpg"
    stage = "v3"
    expected = json.loads((root / "measurements" / f"{stage}{i:03}.json").read_text())
    image = _work_copy(_read_image(str(root / "photos" / name)))
    subject = find_subject(image, detect_objects_yolo(image))
    assert subject["subject_method"] == expected["subject_method"], name
    assert subject["fill_rate"] == expected["fill_rate"], name
    if subject["mask"] is None:
        continue
    h, w = image.shape[:2]
    shapes, _ = cv2.findContours(subject["mask"], cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    outline = [cv2.approxPolyDP(c, 1, True).reshape(-1, 2).tolist() for c in shapes if len(c) > 2]
    regions[name] = dict(width=w, height=h, box=subject["bbox"], outline=outline)
(root / "regions.json").write_text(json.dumps(regions))
print("Verified 150, with regions:", len(regions))
