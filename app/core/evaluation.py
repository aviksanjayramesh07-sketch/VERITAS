"""Offline scoring of human-reviewed, paired benchmark observations."""
import csv
import io
import math

SYSTEMS = ('LLM', 'Basic RAG', 'VERITAS')
FIELDS = ('question_id','system','correct','complete','unsupported','seconds','api_attempts')


def summarize(raw):
    reader = csv.DictReader(io.StringIO(raw))
    if not set(FIELDS).issubset(reader.fieldnames or []):
        raise ValueError('Missing required CSV columns')
    rows = {}
    for row in reader:
        q, s = row['question_id'].strip(), row['system'].strip()
        if not q or s not in SYSTEMS or (q,s) in rows:
            raise ValueError('Invalid or duplicate question/system pair')
        flags = [int(row[k]) for k in FIELDS[2:5]]
        seconds, calls = float(row['seconds']), int(row['api_attempts'])
        if any(v not in (0,1) for v in flags) or not math.isfinite(seconds) or seconds < 0 or calls < 0:
            raise ValueError('Invalid measurement')
        rows[q,s] = (*flags,seconds,calls)
    paired = sorted(q for q in {q for q,s in rows} if all((q,s) in rows for s in SYSTEMS))
    if not paired: raise ValueError('No complete three-system question sets')
    return [dict(system=s,questions=len(paired),accuracy=100*sum(rows[q,s][0] for q in paired)/len(paired),completeness=100*sum(rows[q,s][1] for q in paired)/len(paired),unsupported_rate=100*sum(rows[q,s][2] for q in paired)/len(paired),mean_seconds=sum(rows[q,s][3] for q in paired)/len(paired),api_attempts=sum(rows[q,s][4] for q in paired)) for s in SYSTEMS], len(rows)-3*len(paired)
