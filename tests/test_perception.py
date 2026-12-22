"""Scene checks on generated pixels, independent of the marketplace sample."""
import unittest
from unittest.mock import patch

import cv2
import numpy as np
import testenv  # noqa: F401
from filters import perception as p
from filters.score_calculator import calculate_quality_score as score


class SceneTest(unittest.TestCase):
    def test_hotspot_requires_transition(self):
        gray = np.full((300, 300), 85, np.uint8)
        cv2.circle(gray, (150, 150), 20, 255, -1)
        self.assertEqual(p.hotspot(gray), 0)
        cv2.circle(gray, (150, 150), 30, 210, 8)
        self.assertGreater(p.hotspot(gray), 0)

    def test_opposing_bars(self):
        gray = np.zeros((100, 200), np.uint8)
        self.assertEqual(p.letterbox(gray), 0)
        gray[20:] = 120
        self.assertEqual(p.letterbox(gray), 0)
        gray[-20:] = 0
        self.assertAlmostEqual(p.letterbox(gray), .4)

    def test_studio(self):
        frame = np.full((200, 200, 3), 255, np.uint8)
        frame[50:150, 50:150] = 100
        subject = {"subject_method": "однородный фон"}
        self.assertIsNone(p.analyze_scene(frame, subject)["musiq"])
        frame[:10] = 0
        self.assertFalse(p.studio_backdrop(frame, subject))

    @patch.object(p, "opinion", return_value=80.)
    def test_contacts_require_detector(self, _):
        frame = np.full((200, 200, 3), 130, np.uint8)
        subject = {"subject_method": "YOLO", "bbox": (0, 0, 130, 180)}
        self.assertEqual(p.analyze_scene(frame, subject)["edge_contacts"], 2)
        subject["subject_method"] = "центральная область"
        self.assertEqual(p.analyze_scene(frame, subject)["edge_contacts"], 0)

    def test_stricter_score(self):
        sample = dict(image_width=400, image_height=300, fill_rate=.6)
        rule = score(sample)["score"]
        self.assertGreater(rule, 5.5)
        self.assertLess(rule, 10)
        self.assertEqual(score(dict(sample, musiq=50))["score"], 5.5)
        self.assertEqual(score(dict(sample, musiq=100))["score"], rule)
        self.assertEqual(score(dict(sample, musiq=0, bar_fraction=.5))["score"], 1)

    def test_real_model_blur(self):
        frame = np.full((480, 640, 3), 205, np.uint8)
        cv2.rectangle(frame, (120, 80), (520, 400), (40, 80, 120), -1)
        cv2.putText(frame, "PRODUCT", (170, 260), cv2.FONT_HERSHEY_SIMPLEX, 2, (255,)*3, 3)
        self.assertGreater(p.opinion(frame), p.opinion(cv2.GaussianBlur(frame, (0, 0), 6)))
