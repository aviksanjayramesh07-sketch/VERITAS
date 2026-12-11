"""Validate model-proposed claim-level evidence links without extra API calls."""
def validated_links(claims, proposed, allowed):
    result = {}
    for claim in claims:
        ids = proposed.get(claim, [])
        if isinstance(ids, list):
            result[claim] = list(dict.fromkeys(i for i in ids if isinstance(i, str) and i in allowed))
    return result
