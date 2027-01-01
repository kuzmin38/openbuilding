"""Explicit, empty-database-only demo import."""
import json
from pathlib import Path


def load_demo(store, path):
    if store.snapshot()['buildings']:
        raise ValueError('Demo import requires an empty database')
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    for b in data['buildings']:
        bid = store.add_building(b['name'],b['location'],b['floors'],b['units'])
        for section, content in b.get('passport',{}).items():
            store.set_passport(bid,section,content)
        for r in b.get('risers',[]):
            rid = store.add_riser(bid,r['label'],r['system'],r['units'])
            store.set_riser_state(rid,r['state'])
            if r.get('inspection'):
                ins = r['inspection']
                iid = store.add_inspection(rid,ins['title'])
                for visit in ins['visits']: store.record_visit(iid,**visit)
        for q in b.get('incidents',[]):
            qid = store.add_incident(bid,q['title'],q['detail'])
            store.set_incident_status(qid,q['status'])
