import os
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


class DashboardSmokeTests(unittest.TestCase):
    @patch.dict(os.environ, {"KALSHI_AI_TEST_MODE": "1"})
    def test_every_navigation_page_renders_without_exceptions(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "app.py"), default_timeout=20)
        app.run()

        self.assertEqual(len(app.exception), 0, [item.message for item in app.exception])
        pages = [
            "5. News & context",
            "2. Practice trades",
            "4. Results",
            "6. AI research & controls",
            "7. How to use",
            "1. Find markets",
            "3. Demo account",
        ]
        for page in pages:
            navigation = next(
                radio for radio in app.radio
                if radio.label == "Go to"
            )
            navigation.set_value(page).run()
            self.assertEqual(
                len(app.exception),
                0,
                f"Page failed to render: {page}; errors: {[item.message for item in app.exception]}",
            )


if __name__ == "__main__":
    unittest.main()
