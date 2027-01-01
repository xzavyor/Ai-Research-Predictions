"""Disabled legacy headline harvester.

Automated Google News RSS collection was removed until a provider licence
clearly covers commercial ingestion, caching, display and AI processing.
Use the Discover page's direct publisher links or a specifically licensed
provider adapter instead.
"""


def search_news(query, limit=15):
    """Fail closed rather than collecting publisher snippets without rights."""
    raise RuntimeError(
        "Automated headline harvesting is disabled pending a source licence. "
        "Use the app's direct publisher links or an approved API provider."
    )
