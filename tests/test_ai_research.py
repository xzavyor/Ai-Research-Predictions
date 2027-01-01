import unittest
from unittest.mock import Mock, patch

import requests

from ai_research import summarize_external_news


class AIResearchTests(unittest.TestCase):
    @patch("ai_research.requests.post")
    def test_sends_only_independent_article_fields_and_returns_summary(self, post):
        response = Mock()
        response.json.return_value = {
            "choices": [{"message": {"content": "Coverage is mixed [1]."}}]
        }
        response.raise_for_status.return_value = None
        post.return_value = response

        result = summarize_external_news(
            "inflation report",
            [{
                "title": "Inflation report released",
                "summary": "Prices rose modestly.",
                "source_name": "Example News",
                "published_at": "2027-01-01T10:00:00Z",
                "link": "https://example.com/article",
            }],
            "test-key",
        )
        self.assertEqual(result, "Coverage is mixed [1].")
        body = post.call_args.kwargs["json"]
        self.assertEqual(body["model"], "openai/gpt-oss-20b")
        self.assertIn("Kalshi Data", body["messages"][0]["content"])
        self.assertNotIn("https://example.com/article", body["messages"][1]["content"])

    def test_requires_topic_key_and_articles(self):
        with self.assertRaises(ValueError):
            summarize_external_news("", [], "key")
        with self.assertRaises(ValueError):
            summarize_external_news("topic", [], "key")
        with self.assertRaises(ValueError):
            summarize_external_news("topic", [{"title": "headline"}], "")

    @patch("ai_research.requests.post")
    def test_surfaces_provider_http_errors(self, post):
        response = Mock()
        response.raise_for_status.side_effect = requests.HTTPError("rate limited")
        post.return_value = response
        with self.assertRaises(requests.HTTPError):
            summarize_external_news("topic", [{"title": "headline"}], "test-key")


if __name__ == "__main__":
    unittest.main()
