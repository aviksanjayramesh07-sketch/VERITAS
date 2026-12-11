import re
from datetime import date


def current_role_query(query: str, today=None) -> bool:
    """Identify current officeholder queries, not historical or daily values."""
    q = query.casefold()
    today = today or date.today()
    if not re.search(r"\b(ceo|cfo|coo|director|chairperson|chairman|president|prime minister)\b", q):
        return False
    if not re.search(r"\b(current|currently|as of|today)\b", q):
        return False
    if re.search(r"\b(yesterday|tomorrow|revenue|salary|price|appointed|resigned|former|when|how much)\b", q):
        return False
    dates = re.findall(r"\b\d{4}-\d{2}-\d{2}\b", q)
    return all(d == today.isoformat() for d in dates) and not re.search(r"\b(?:19|20)\d{2}\b", re.sub(r"\d{4}-\d{2}-\d{2}", "", q))
