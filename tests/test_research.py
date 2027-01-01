import unittest
from unittest.mock import Mock, patch

import requests

from research import search_news


class NewsSearchTests(unittest.TestCase):
    @patch("research.requests.get")
    def test_parses_headline_source_date_and_summary(self, get):
        response = Mock()
        response.content = b"""<?xml version='1.0'?>
        <rss><channel><item>
          <title>Example headline &amp; update</title>
          <link>https://news.google.com/articles/example</link>
          <pubDate>Fri, 01 Jan 2027 18:00:00 GMT</pubDate>
          <source url="https://example.com/news">Example News</source>
          <description><![CDATA[<p>Useful summary text.</p>]]></description>
        </item></channel></rss>"""
        response.raise_for_status.return_value = None
        get.return_value = response

        articles = search_news("example topic")
        self.assertEqual(len(articles), 1)
        self.assertEqual(articles[0]["title"], "Example headline & update")
        self.assertEqual(articles[0]["source_name"], "Example News")
        self.assertEqual(articles[0]["source_domain"], "example.com")
        self.assertIn("Useful summary text", articles[0]["summary"])
        get.assert_called_once()

    def test_rejects_empty_query(self):
        with self.assertRaises(ValueError):
            search_news("  ")

    @patch("research.requests.get")
    def test_surfaces_http_errors(self, get):
        response = Mock()
        response.raise_for_status.side_effect = requests.HTTPError("rate limited")
        get.return_value = response
        with self.assertRaises(requests.HTTPError):
            search_news("example topic")


if __name__ == "__main__":
    unittest.main()
