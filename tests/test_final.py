import unittest
from types import SimpleNamespace
from unittest.mock import patch

import cv2
import httpx
import numpy as np

from filters.score_calculator import resolution_penalty, calculate_quality_score
from upload import validate_image
from ollama.ollama_access import _fallback_recommendations
import ml_client


def upload(data, name="фото.jpg"):
    return SimpleNamespace(name=name, size=len(data), getvalue=lambda: data)


class UploadTest(unittest.TestCase):
    def setUp(self):
        image = np.full((480, 640, 3), 130, np.uint8)
        self.jpg = cv2.imencode(".jpg", image)[1].tobytes()
        self.png = cv2.imencode(".png", image)[1].tobytes()

    def test_limit_inclusive(self):
        data = self.jpg.ljust(10 * 1024 * 1024, b"\0")
        self.assertTrue(validate_image(upload(data))[0])
        self.assertFalse(validate_image(upload(data + b"x"))[0])

    def test_signatures(self):
        self.assertTrue(validate_image(upload(self.png, "TEST.PNG"))[0])
        self.assertFalse(validate_image(upload(self.png))[0])
        self.assertFalse(validate_image(upload(self.jpg, "bad.bmp"))[0])
        self.assertFalse(validate_image(upload(b"\xff\xd8broken"))[0])
        self.assertFalse(validate_image(upload(b""))[0])

    def test_http_limit(self):
        result = ml_client.analyze_image(self.jpg.ljust(10 * 1024 * 1024, b"\0"))
        self.assertEqual(result["image_width"], 640)
        self.assertIn("quality_score", result)

    def test_http_png(self):
        self.assertEqual(ml_client.analyze_image(self.png)["image_height"], 480)

    def test_unavailable_advice(self):
        with patch("ml_client.httpx.stream", side_effect=httpx.ConnectError("offline")):
            self.assertIn("недоступен", "".join(ml_client.stream_recommendations({})))


class AssessmentTest(unittest.TestCase):
    def test_grabcut_independent_of_previous_images(self):
        from filters.subject import _grabcut_mask
        image = np.random.default_rng(42).integers(0, 100, (180, 240, 3), dtype=np.uint8)
        image[42:155, 55:200] += 100
        first = _grabcut_mask(image)
        self.assertIsNotNone(first)
        cv2.setRNGSeed(5678)
        np.testing.assert_array_equal(first, _grabcut_mask(image))

    def test_rotated(self):
        for size in (200, 400, 600, 800):
            self.assertEqual(resolution_penalty(900, size), resolution_penalty(size, 900))

    def test_resolution_progression(self):
        values = [resolution_penalty(1000, i) for i in range(100, 801)]
        self.assertEqual(values, sorted(values, reverse=True))
        self.assertEqual(resolution_penalty(800, 600), 0)
        self.assertGreater(resolution_penalty(900, 300), resolution_penalty(900, 500))

    def test_score_verdict_boundary(self):
        result = calculate_quality_score(dict(fill_rate=0.5, dark_severity=0.4))
        self.assertEqual((result["score"], result["verdict"]), (9, "Отлично"))

    def test_advice_no_truncation(self):
        tips = _fallback_recommendations(dict(issues=[
            "Фото размыто", "Фото слишком тёмное", "Низкий контраст",
            "Низкое разрешение", "Цифровой шум", "Фото сильно сжато"]))
        for key in ("фокус", "экспозицию", "объектив", "800", "шум", "пересжатия"):
            self.assertIn(key, tips)
