"""Independent whole-frame quality estimate and localized photographic risks.

No analysis inputs other than pixels and the existing subject extraction.
"""
from functools import lru_cache
import math
from pathlib import Path
import cv2
import numpy as np
import torch

WEIGHTS = Path(__file__).resolve().parents[2] / "models" / "musiq.pth"


@lru_cache(maxsize=1)
def model():
    from pyiqa.archs.musiq_arch import MUSIQ
    torch.set_num_threads(min(4, torch.get_num_threads()))
    net = MUSIQ(pretrained=False)
    state = torch.load(WEIGHTS, map_location="cpu", weights_only=True)
    net.load_state_dict(state, strict=True)
    return net.eval()


@torch.inference_mode()
def opinion(image):
    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    x = torch.from_numpy(rgb).permute(2, 0, 1).float().unsqueeze(0) / 255
    value = float(model()(x).item())
    if not math.isfinite(value):
        raise ValueError("Invalid MUSIQ output")
    return round(max(0., min(100., value)), 3)


def studio_backdrop(image, subject):
    """High-key catalogue shots are not natural scenes. Require a real foreground."""
    if subject["subject_method"] != "однородный фон":
        return False
    h, w = image.shape[:2]
    band = max(1, round(0.03 * min(h, w)))
    white = image.min(axis=2) >= 245
    borders = [white[:band], white[-band:], white[:, :band], white[:, -band:]]
    return all(side.mean() >= .95 for side in borders) and white.mean() > .40


def letterbox(gray):
    """Fraction covered by opposing near-black bars. Ignore uniform dark frames."""
    if np.percentile(gray, 95) < 60:
        return 0.
    result = 0.
    for view in (gray, gray.T):
        dark = (view < 12).mean(axis=1) >= .98
        top, bottom = int(np.argmax(~dark)), int(np.argmax(~dark[::-1]))
        if min(top, bottom) >= len(view) * .05:
            result = max(result, (top + bottom) / len(view))
    return result


def hotspot(gray):
    """Compact clipped core with a softer halo, not a white wall or studio sweep."""
    h, w = gray.shape
    n, _, stats, centers = cv2.connectedComponentsWithStats((gray >= 248).astype(np.uint8))
    severity = 0.
    for i in range(1, n):
        x, y, width, height, area = map(int, stats[i])
        share = area / gray.size
        if not .001 <= share <= .12 or area < .25 * width * height:
            continue
        cx, cy = centers[i]
        if not (.08*w < cx < .92*w and .08*h < cy < .92*h):
            continue
        margin = max(3, round(math.sqrt(area)))
        if min(x, y, w-x-width, h-y-height) < 1:
            continue
        region = gray[max(y-margin,0):y+height+margin, max(x-margin,0):x+width+margin]
        # A hard-edged white label lacks the luminous transition around a reflection.
        if np.median(region) < 175 and np.mean((region >= 190) & (region < 248)) >= .08:
            severity = max(severity, min(1., math.sqrt(share / .02)))
    return round(severity, 3)


def analyze_scene(image, subject):
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    studio = studio_backdrop(image, subject)
    # Do not infer cropping from GrabCut: it deliberately treats borders as background.
    near_edges = 0
    if subject["subject_method"] == "YOLO" and subject["bbox"] is not None:
        x0, y0, x1, y1 = subject["bbox"]
        h, w = gray.shape
        near_edges = sum(d < .015 for d in (x0/w, y0/h, 1-x1/w, 1-y1/h))
    return {
        "musiq": None if studio else opinion(image),
        "studio_backdrop": studio,
        "glare_risk": 0. if studio else hotspot(gray),
        "bar_fraction": round(letterbox(gray), 4),
        "edge_contacts": int(near_edges),
    }
