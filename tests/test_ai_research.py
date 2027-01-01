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
    def test_raw_query_is_not_sent_to_ai_and_kalshi_references_are_filtered(self, post):
        response = Mock()
        response.json.return_value = {
            "choices": [{"message": {"content": "Independent coverage is limited [1]."}}]
        }
        response.raise_for_status.return_value = None
        post.return_value = response
        articles = [
            {"title": "General economic report", "summary": "Official data was released."},
            {"title": "Kalshi market price moves", "summary": "Market activity."},
            {"title": "KXINFLATION-2027 order book update", "summary": "YES bid changed."},
        ]

        summarize_external_news("RAW KALSHI CONTRACT QUESTION", articles, "test-key")

        prompt = post.call_args.kwargs["json"]["messages"][1]["content"]
        self.assertNotIn("RAW KALSHI CONTRACT QUESTION", prompt)
        self.assertIn("General economic report", prompt)
        self.assertNotIn("Kalshi market price", prompt)
        self.assertNotIn("KXINFLATION", prompt)

    def test_rejects_only_kalshi_related_source_material(self):
        with self.assertRaisesRegex(ValueError, "No eligible independent-news sources"):
            summarize_external_news(
                "topic",
                [{"title": "Kalshi order book", "summary": "Kalshi market details"}],
                "test-key",
            )

    @patch("ai_research.requests.post")
    def test_surfaces_provider_http_errors(self, post):
        response = Mock()
        response.raise_for_status.side_effect = requests.HTTPError("rate limited")
        post.return_value = response
        with self.assertRaises(requests.HTTPError):
            summarize_external_news("topic", [{"title": "headline"}], "test-key")


if __name__ == "__main__":
    unittest.main()
