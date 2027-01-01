import unittest

from research import search_news


class LegacyNewsSearchTests(unittest.TestCase):
    def test_legacy_headline_harvester_fails_closed(self):
        with self.assertRaisesRegex(RuntimeError, "source licence"):
            search_news("College Football")


if __name__ == "__main__":
    unittest.main()
