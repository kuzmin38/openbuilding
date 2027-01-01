"""Data layer: explicit building IDs, validated riser membership and audit events."""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS buildings (id INTEGER PRIMARY KEY, name TEXT NOT NULL, location TEXT NOT NULL DEFAULT '', floors INTEGER NOT NULL CHECK(floors>0), units INTEGER NOT NULL CHECK(units>0));
CREATE TABLE IF NOT EXISTS passport (building_id INTEGER NOT NULL REFERENCES buildings(id), section TEXT NOT NULL, content TEXT NOT NULL, PRIMARY KEY(building_id, section));
CREATE TABLE IF NOT EXISTS risers (id INTEGER PRIMARY KEY, building_id INTEGER NOT NULL REFERENCES buildings(id), label TEXT NOT NULL, system TEXT NOT NULL, units TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'unknown', updated_at TEXT NOT NULL, UNIQUE(building_id,label));
CREATE TABLE IF NOT EXISTS incidents (id INTEGER PRIMARY KEY, building_id INTEGER NOT NULL REFERENCES buildings(id), title TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'open', created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS inspections (id INTEGER PRIMARY KEY, riser_id INTEGER NOT NULL REFERENCES risers(id), title TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS visits (inspection_id INTEGER NOT NULL REFERENCES inspections(id), unit INTEGER NOT NULL, result TEXT NOT NULL, note TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL, PRIMARY KEY(inspection_id,unit));
CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, kind TEXT NOT NULL, entity_id INTEGER NOT NULL, detail TEXT NOT NULL, created_at TEXT NOT NULL);
"""
SECTIONS = {"heating", "cold_water", "hot_water", "sewage", "equipment", "access", "notes"}
SYSTEMS = {"heating", "cold_water", "hot_water", "sewage", "other"}
VISIT_RESULTS = {"checked", "no_access", "finding"}
RISER_STATES = {"open", "closed", "unknown"}
INCIDENT_STATES = {"open", "in_progress", "resolved"}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def clean(value, name, limit=4000, required=True):
    if not isinstance(value, str):
        raise ValueError(f"{name} must be text")
    value = value.strip()
    if (required and not value) or len(value) > limit:
        raise ValueError(f"Invalid {name} (maximum {limit} characters)")
    return value


def positive(value, name, maximum=100000):
    if type(value) is not int or not 1 <= value <= maximum:
        raise ValueError(f"{name} must be an integer in 1..{maximum}")
    return value


class Store:
    def __init__(self, path):
        self.path = str(path)
        with self.connect() as c:
            c.executescript(SCHEMA)

    @contextmanager
    def connect(self):
        c = sqlite3.connect(self.path, timeout=10)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys = ON")
        try:
            with c:
                yield c
        finally:
            c.close()

    @staticmethod
    def one(c, table, identifier):
        # table is an internal constant, never request input.
        row = c.execute(f"SELECT * FROM {table} WHERE id=?", (positive(identifier, 'id'),)).fetchone()
        if row is None:
            raise ValueError(f"Unknown {table} id")
        return dict(row)

    @staticmethod
    def event(c, kind, identifier, detail):
        c.execute("INSERT INTO events(kind,entity_id,detail,created_at) VALUES (?,?,?,?)", (kind, identifier, detail, now()))

    def add_building(self, name, location, floors, units):
        name, location = clean(name, 'name', 200), clean(location, 'location', 300, False)
        floors, units = positive(floors, 'floors', 300), positive(units, 'units')
        with self.connect() as c:
            i = c.execute("INSERT INTO buildings(name,location,floors,units) VALUES (?,?,?,?)", (name, location, floors, units)).lastrowid
            self.event(c, 'building.created', i, name)
            return i

    def set_passport(self, building_id, section, content):
        if section not in SECTIONS: raise ValueError('Unknown passport section')
        content = clean(content, 'content', 12000)
        with self.connect() as c:
            self.one(c, 'buildings', building_id)
            c.execute("INSERT INTO passport VALUES (?,?,?) ON CONFLICT(building_id,section) DO UPDATE SET content=excluded.content", (building_id, section, content))
            self.event(c, 'passport.updated', building_id, section)

    def add_riser(self, building_id, label, system, units):
        label = clean(label, 'label', 100)
        if system not in SYSTEMS: raise ValueError('Unknown system')
        if not isinstance(units, list) or not units: raise ValueError('Riser requires unit numbers')
        units = sorted(set(positive(x, 'unit') for x in units))
        with self.connect() as c:
            building = self.one(c, 'buildings', building_id)
            if max(units) > building['units']: raise ValueError('Unit exceeds building unit count')
            i = c.execute("INSERT INTO risers(building_id,label,system,units,updated_at) VALUES (?,?,?,?,?)", (building_id,label,system,json.dumps(units),now())).lastrowid
            self.event(c, 'riser.created', i, label)
            return i

    def set_riser_state(self, riser_id, state):
        if state not in RISER_STATES: raise ValueError('Unknown riser state')
        with self.connect() as c:
            self.one(c, 'risers', riser_id)
            c.execute("UPDATE risers SET state=?,updated_at=? WHERE id=?", (state,now(),riser_id))
            self.event(c, 'riser.state_recorded', riser_id, state)

    def add_incident(self, building_id, title, detail=''):
        title, detail = clean(title,'title',200),clean(detail,'detail',4000,False)
        with self.connect() as c:
            self.one(c, 'buildings', building_id)
            t = now()
            i = c.execute("INSERT INTO incidents(building_id,title,detail,created_at,updated_at) VALUES (?,?,?,?,?)",(building_id,title,detail,t,t)).lastrowid
            self.event(c, 'incident.created', i, title)
            return i

    def set_incident_status(self, incident_id, status):
        if status not in INCIDENT_STATES: raise ValueError('Unknown incident status')
        with self.connect() as c:
            self.one(c,'incidents',incident_id)
            c.execute("UPDATE incidents SET status=?,updated_at=? WHERE id=?",(status,now(),incident_id))
            self.event(c,'incident.status_changed',incident_id,status)

    def add_inspection(self, riser_id, title):
        title = clean(title,'title',200)
        with self.connect() as c:
            self.one(c,'risers',riser_id)
            i = c.execute("INSERT INTO inspections(riser_id,title,created_at) VALUES (?,?,?)",(riser_id,title,now())).lastrowid
            self.event(c,'inspection.started',i,title)
            return i

    def record_visit(self, inspection_id, unit, result, note=''):
        unit = positive(unit,'unit')
        if result not in VISIT_RESULTS: raise ValueError('Unknown visit result')
        note = clean(note,'note',2000,result == 'finding')
        with self.connect() as c:
            inspection = self.one(c,'inspections',inspection_id)
            riser = self.one(c,'risers',inspection['riser_id'])
            if unit not in json.loads(riser['units']): raise ValueError('Unit does not belong to this riser')
            c.execute("INSERT INTO visits VALUES (?,?,?,?,?) ON CONFLICT(inspection_id,unit) DO UPDATE SET result=excluded.result,note=excluded.note,updated_at=excluded.updated_at",(inspection_id,unit,result,note,now()))
            self.event(c,'visit.recorded',inspection_id,json.dumps({'unit':unit,'result':result},ensure_ascii=False))

    def snapshot(self):
        with self.connect() as c:
            out = {t:[dict(row) for row in c.execute(f"SELECT * FROM {t}")] for t in ('buildings','passport','risers','incidents','inspections','visits','events')}
        for r in out['risers']: r['units'] = json.loads(r['units'])
        risers = {r['id']:r for r in out['risers']}
        for i in out['inspections']:
            visits = [v for v in out['visits'] if v['inspection_id'] == i['id']]
            checked = {v['unit'] for v in visits if v['result'] in ('checked','finding')}
            i['remaining'] = sorted(set(risers[i['riser_id']]['units']) - checked)
            i['checked'] = len(checked)
            i['total'] = len(risers[i['riser_id']]['units'])
        out['summary'] = {'buildings':len(out['buildings']),'open_incidents':sum(x['status']!='resolved' for x in out['incidents']),'closed_risers':sum(x['state']=='closed' for x in out['risers']),'remaining_visits':sum(len(x['remaining']) for x in out['inspections'])}
        return out
