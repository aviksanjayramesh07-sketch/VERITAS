
from typing import Any

from tavily import TavilyClient

from app.core.config import settings


class WebSearch:
    """Dedicated Tavily client for live web retrieval."""

    def __init__(self, api_key: str | None = None, client=None):
        self.client = client

        # Use the environment key only when api_key is not explicitly provided.
        key = settings.TAVILY_API_KEY if api_key is None else api_key

        if self.client is None and key:
            self.client = TavilyClient(api_key=key)

    @property
    def available(self) -> bool:
        return self.client is not None

    def search(
        self,
        query: str,
        max_results: int | None = None,
    ) -> dict[str, Any]:
        """Search the web and return Tavily's structured response."""

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Search query cannot be empty.")

        if not self.available:
            raise RuntimeError("Tavily API key is not configured.")

        if max_results is None:
            max_results = settings.WEB_TOP_K

        if (
            not isinstance(max_results, int)
            or isinstance(max_results, bool)
            or max_results < 1
        ):
            raise ValueError("max_results must be a positive integer.")

        response = self.client.search(
            query=query.strip(),
            max_results=max_results,
        )

        if not isinstance(response, dict):
            raise RuntimeError("Tavily returned an invalid response.")

        results = response.get("results", [])

        if not isinstance(results, list):
            raise RuntimeError("Tavily returned an invalid results field.")

        return response


# Default application instance
web_search = WebSearch()
