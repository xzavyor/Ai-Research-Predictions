import unittest
from unittest.mock import Mock, patch

import requests

from ai_research import summarize_research_notes


class AIResearchTests(unittest.TestCase):
    @patch("ai_research.requests.post")
    def test_summarizes_user_authored_notes_without_fetching_sources(self, post):
        response = Mock()
        response.json.return_value = {
            "choices": [{"message": {"content": "The notes support two scenarios [User notes]."}}]
        }
        response.raise_for_status.return_value = None
        post.return_value = response

        result = summarize_research_notes(
            "What could affect this matchup?",
            "The starting quarterback missed practice on Thursday. The backup completed most first-team reps.",
            ["https://www.espn.com/example"],
            "test-key",
        )
        self.assertEqual(result, "The notes support two scenarios [User notes].")
        body = post.call_args.kwargs["json"]
        self.assertEqual(body["model"], "openai/gpt-oss-20b")
        prompt = body["messages"][1]["content"]
        self.assertIn("starting quarterback", prompt)
        self.assertIn("https://www.espn.com/example", prompt)
        self.assertIn("cannot open links", body["messages"][0]["content"].lower())
        self.assertIn("never issue a bet pick", body["messages"][0]["content"].lower())

    def test_requires_question_notes_and_key(self):
        with self.assertRaises(ValueError):
            summarize_research_notes("", "Long enough notes to meet the minimum input length.", [], "key")
        with self.assertRaises(ValueError):
            summarize_research_notes("A specific question", "too short", [], "key")
        with self.assertRaises(ValueError):
            summarize_research_notes("A specific question", "Long enough notes to meet the minimum input length.", [], "")

    @patch("ai_research.requests.post")
    def test_only_user_notes_and_link_references_enter_prompt(self, post):
        response = Mock()
        response.json.return_value = {
            "choices": [{"message": {"content": "Evidence remains incomplete."}}]
        }
        response.raise_for_status.return_value = None
        post.return_value = response

        summarize_research_notes(
            "Research question",
            "My own notes say the roster was updated yesterday and the coach discussed player availability.",
            ["https://www.ncaa.com/news/example"],
            "test-key",
        )
        prompt = post.call_args.kwargs["json"]["messages"][1]["content"]
        self.assertIn("My own notes", prompt)
        self.assertIn("https://www.ncaa.com/news/example", prompt)
        self.assertNotIn("Kalshi market price", prompt)
        self.assertNotIn("order book", prompt.lower())

    @patch("ai_research.requests.post")
    def test_rejects_provider_http_errors_with_safe_message(self, post):
        response = Mock()
        response.raise_for_status.side_effect = requests.HTTPError("rate limited")
        post.return_value = response
        with self.assertRaisesRegex(RuntimeError, "AI provider could not complete"):
            summarize_research_notes(
                "A specific question",
                "My own research notes are long enough to pass the minimum input size.",
                [],
                "test-key",
            )


if __name__ == "__main__":
    unittest.main()
