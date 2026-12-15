"""Read-only research inspection; fresh requests require explicit confirmation."""
import json
from datetime import datetime, timezone
from app.core.evaluation import summarize, FIELDS


def graph_source(detail):
    # JSON quoting protects DOT labels; identifiers are generated locally.
    lines = ['digraph G {', 'rankdir=LR;', 'node [shape=box, style=rounded];', 'a [label='+json.dumps('Stored answer (stale)' if detail['stale'] else 'Stored answer')+'];']
    claims, urls = {}, {}
    for edge in detail['dependencies'][:60]:
        claim, url = edge['claim'], edge['url']
        if claim not in claims:
            claims[claim] = 'c'+str(len(claims))
            lines += [claims[claim]+' [label='+json.dumps(claim[:180],ensure_ascii=False)+'];', 'a -> '+claims[claim]+';']
        if url not in urls:
            urls[url] = 'u'+str(len(urls))
            lines.append(urls[url]+' [label='+json.dumps(url[:150],ensure_ascii=False)+'];')
        lines.append(claims[claim]+' -> '+urls[url]+';')
    for i, assessment in enumerate(detail.get('assessments', [])[:20]):
        aid='s'+str(i)
        lines.extend([aid+' [label='+json.dumps('Assessment '+str(i+1))+'];','a -> '+aid+';'])
        ids=set(assessment.get('supporting_evidence_ids', []))
        for j,e in enumerate(assessment.get('evidence', [])[:20]):
            if e.get('evidence_id') not in ids: continue
            eid=aid+'e'+str(j)
            label=str(e.get('title') or e.get('url') or e.get('source') or 'Evidence')[:150]
            lines.extend([eid+' [label='+json.dumps(label)+'];',aid+' -> '+eid+';'])
    return '\n'.join(lines+['}'])


def render(st, get, post):
    tab = st.radio('Research workspace', ['Evidence graph','Knowledge timeline','Evaluation'], horizontal=True)
    if tab == 'Evaluation':
        st.caption('Import actual human-reviewed measurements. No API requests are made. Only questions measured on all three systems are compared.')
        st.download_button('Download CSV template', ','.join(FIELDS)+'\n', 'evaluation.csv', 'text/csv')
        f = st.file_uploader('Completed benchmark CSV', type=['csv'])
        if f:
            try:
                if f.size > 2_000_000: raise ValueError('CSV exceeds 2 MB')
                metrics, excluded = summarize(f.getvalue().decode('utf-8-sig'))
                st.dataframe(metrics, use_container_width=True)
                st.caption(f'Excluded unpaired observations: {excluded}. Accuracy and completeness are human-reviewed percentages; unsupported rate is the percentage of answers with unsupported claims.')
                st.bar_chart(metrics, x='system', y='accuracy')
            except (ValueError, TypeError, KeyError) as exc: st.error(str(exc))
        return
    try:
        if tab == 'Knowledge timeline':
            response = get('/monitoring/notifications?limit=100'); response.raise_for_status()
            for n in response.json().get('notifications', []):
                if not n.get('verified'): continue
                with st.expander(str(n.get('detected_at',''))+' | '+str(n.get('source_title','Source change'))):
                    st.write(n.get('summary',''))
                    st.write('Previous:', n.get('previous_facts') or n.get('old_content',''))
                    st.write('Updated:', n.get('updated_facts') or n.get('new_content',''))
                    st.write(n.get('source_url',''))
            st.caption('Verified notifications only. The answer graph shows current stale status, not a historical per-event impact count.')
            return
        response = get('/research/answers'); response.raise_for_status()
        answers = response.json()['answers']
        if not answers:
            st.info('No indexed answers yet.'); return
        choices = {a['id']:a for a in answers}
        ident = st.selectbox('Stored research', list(choices), format_func=lambda i: ('STALE | ' if choices[i]['stale'] else '')+choices[i]['query'][:120]+' | '+datetime.fromtimestamp(choices[i]['created'],timezone.utc).strftime('%d %b %H:%M UTC'))
        response = get('/research/answers/'+ident); response.raise_for_status(); detail=response.json()
        with st.expander('Stored answer'):
            st.write(detail['answer'])
        if detail['stale']: st.warning('Potentially outdated: fresh verification recommended.')
        st.graphviz_chart(graph_source(detail))
        st.caption('Stored web links and assessment-level supporting evidence. Associations do not establish independent factual accuracy.')
        if detail['dependencies']: st.dataframe(detail['dependencies'],use_container_width=True)
        if not detail['dependencies'] and not detail.get('assessments'): st.info('No stored evidence associations for this historical answer.')
        confirm = st.checkbox('Allow a fresh API request (uses quota)',key='confirm_'+ident)
        if not detail.get('source_mode'): st.caption('Original source settings unavailable; reverify from the original conversation instead.')
        if st.button('Reverify answer',disabled=not confirm or not detail.get("source_mode")):
            with st.spinner('Researching again…'):
                response=post('/query',json={'query':detail['query'],'reuse_recent':False,'source_mode':detail['source_mode'],'document_ids':detail.get('document_ids',[])})
                if response.status_code==429: st.warning('Quota reached. Try after reset.'); return
                response.raise_for_status()
                result=response.json()['result']
                st.write(result.get('answer','No answer returned'))
                st.caption('Fresh result: '+str(result.get('decision'))+'. Previous record retained for audit.')
    except Exception:
        st.error('Research data unavailable. Check backend connection and logs.')
