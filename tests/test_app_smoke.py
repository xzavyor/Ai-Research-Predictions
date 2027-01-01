import os
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


class DashboardSmokeTests(unittest.TestCase):
    @patch.dict(os.environ, {"KALSHI_AI_TEST_MODE": "1"})
    def test_research_and_source_pages_render_without_exceptions(self):
        app = AppTest.from_file(
            str(Path(__file__).resolve().parent.parent / "app.py"),
            default_timeout=30,
        )
        app.run()
        self.assertEqual(len(app.exception), 0, [item.message for item in app.exception])

        for page in [
            "Sports Board",
            "Discover",
            "Research Lab",
            "Sources & Permissions",
            "Settings",
        ]:
            navigation = next(radio for radio in app.radio if radio.label == "WORKSPACE")
            navigation.set_value(page).run()
            self.assertEqual(
                len(app.exception),
                0,
                f"Page failed to render: {page}; errors: {[item.message for item in app.exception]}",
            )

    @patch.dict(os.environ, {"KALSHI_AI_TEST_MODE": "1"})
    def test_sports_board_defaults_to_college_football(self):
        app = AppTest.from_file(
            str(Path(__file__).resolve().parent.parent / "app.py"),
            default_timeout=30,
        )
        app.run()
        self.assertEqual(len(app.exception), 0, [item.message for item in app.exception])
        self.assertTrue(any("College Football" in button.label for button in app.button))


if __name__ == "__main__":
    unittest.main()
