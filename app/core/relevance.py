"""Cheap, conservative guard for explicit founding-year/founder questions."""
import re


def founding_gaps(query, claims):
    q = query.casefold()
    if not re.search(r'\b(found(?:ed|er|ers|ing)?|establish(?:ed|ment)?)\b', q):
        return []
    text = ' '.join(claims)
    gaps = []
    if re.search(r'\b(when|year|date)\b', q) and not re.search(r'\b(?:1[0-9]{3}|20[0-9]{2})\b', text):
        gaps.append('Requested founding year or date is missing.')
    if re.search(r'\b(who|founders?)\b', q) and not re.search(r'\b(?:founded|established|started|created)\s+(?:in\s+\d{4}\s+)?by\s+\S+|\b(?:founder|founders|co-founder|co-founders)\s+(?:is|are|was|were|of)\b|\b[A-Z][\w.-]+(?:\s+[A-Z][\w.-]+)+\s+(?:and\s+[^.]+?\s+)?(?:co-)?founded\b', text):
        gaps.append('Requested founder identity is not explicitly stated.')
    return gaps
