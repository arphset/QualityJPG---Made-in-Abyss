import unittest
from unittest.mock import patch

import testenv  # noqa: F401
import report_view as view


class ScoreDisplayTest(unittest.TestCase):
    @patch.object(view, "st")
    def test_only_model(self, ui):
        view.render_scores(6.4, "Удовлетворительно", 10., 6.4)
        view.render_penalties(["Оценка снимка целиком (MUSIQ): -3.6"])
        ui.markdown.assert_called_once()
        cards = ui.markdown.call_args.args[0]
        self.assertEqual(cards.count("6.4/10"), 2)
        self.assertIn("10.0/10", cards)
        self.assertNotIn("-3.6", cards)

    def test_lower_rule_and_additional_loss(self):
        text = view.score_summary(6.5, 6.7, 5.4)
        self.assertIn("техническую", text)
        self.assertIn("6.5 − 1.1 = 5.4", text)

    def test_white_background_and_legacy(self):
        self.assertIn("пропущена", view.score_summary(9., None, 9.))
        self.assertIn("старом", view.score_summary(None, None, 8.))
        self.assertIn("совпали", view.score_summary(8., 8., 8.))
