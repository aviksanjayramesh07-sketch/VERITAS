def outcome(item):
    if item.get('status') == 'failure': return 'Error'
    status=(item.get('details') or {}).get('answer_status')
    if status=='verified': return 'Verified'
    if status=='partially_verified': return 'Partial'
    if status=='insufficient_evidence' or item.get('decision')=='abstain': return 'Abstained'
    return 'Completed (legacy)'
