
import hashlib
import logging
import re
from typing import Any

import httpx
from bs4 import BeautifulSoup

from app.monitoring import change_store


logger = logging.getLogger(__name__)

USER_AGENT = "VERITAS-ChangeMonitor/1.0"


def normalize_content(content: str) -> str:
    """Normalize webpage text before comparing snapshots."""
    content = content.lower()
    content = re.sub(r"\s+", " ", content)
    content = re.sub(r"[^\w\s]", "", content)
    return content.strip()


def content_hash(content: str) -> str:
    normalized = normalize_content(content)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def fetch_page(url: str) -> str:
    """Fetch a webpage and extract its readable text."""
    with httpx.Client(
        timeout=20,
        follow_redirects=True,
        headers={"User-Agent": USER_AGENT},
    ) as client:
        response = client.get(url)
        response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    for element in soup([
        "script",
        "style",
        "nav",
        "footer",
        "header",
        "noscript",
    ]):
        element.decompose()

    text = soup.get_text(separator=" ", strip=True)
    text = re.sub(r"\s+", " ", text)

    if len(text) < 50:
        raise ValueError("Webpage returned too little readable text.")

    return text[:50000]


def check_source(source_id: int) -> dict[str, Any]:
    """Check one source and detect meaningful content changes."""
    source = change_store.get_source(source_id)

    if not source:
        return {"status": "error", "message": "Source not found."}

    if not source["is_active"]:
        return {"status": "skipped", "message": "Source is inactive."}

    try:
        new_content = fetch_page(source["url"])
        old_content = source["baseline_content"]

        old_hash = content_hash(old_content)
        new_hash = content_hash(new_content)

        if old_hash == new_hash:
            change_store.update_source_snapshot(
                source_id,
                new_content,
            )

            return {
                "status": "unchanged",
                "source_id": source_id,
            }

        logger.info("Content change detected for source %s", source_id)

        return {
            "status": "change_detected",
            "source_id": source_id,
            "title": source["title"],
            "url": source["url"],
            "old_content": old_content,
            "new_content": new_content,
        }

    except Exception as exc:
        logger.exception("Source check failed: %s", source_id)

        return {
            "status": "error",
            "source_id": source_id,
            "message": str(exc),
        }


def check_all_sources() -> list[dict[str, Any]]:
    """Check all active monitored sources."""
    results = []

    for source in change_store.list_sources(active_only=True):
        results.append(check_source(source["id"]))

    return results
