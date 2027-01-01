import json
import tempfile
import unittest
from pathlib import Path
from openbuilding.store import Store
from openbuilding.demo import load_demo


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.s = Store(Path(self.tmp.name)/'test.sqlite3')
        self.b = self.s.add_building('Test building','Fictional site',3,12)
        self.r = self.s.add_riser(self.b,'T1','hot_water',[1,5,9])

    def test_passport_updates(self):
        self.s.set_passport(self.b,'heating','Initial')
        self.s.set_passport(self.b,'heating','Updated')
        self.assertEqual(self.s.snapshot()['passport'][0]['content'],'Updated')
        with self.assertRaises(ValueError): self.s.set_passport(self.b,'invented','x')

    def test_inspection_no_access_remaining(self):
        i = self.s.add_inspection(self.r,'Trial')
        self.s.record_visit(i,1,'checked')
        self.s.record_visit(i,5,'no_access','Try tomorrow')
        self.s.record_visit(i,9,'finding','Example')
        self.assertEqual(self.s.snapshot()['inspections'][0]['remaining'],[5])
        self.s.record_visit(i,5,'checked')
        self.assertEqual(self.s.snapshot()['inspections'][0]['remaining'],[])
        self.assertEqual(len(self.s.snapshot()['visits']),3)

    def test_unknown_unit_and_building(self):
        i = self.s.add_inspection(self.r,'Trial')
        with self.assertRaises(ValueError): self.s.record_visit(i,2,'checked')
        with self.assertRaises(ValueError): self.s.add_riser(self.b,'T2','hot_water',[13])
        with self.assertRaises(ValueError): self.s.add_incident(99,'Unknown')
        with self.assertRaises(ValueError): self.s.record_visit(i,1,'finding','')
        self.assertFalse(self.s.snapshot()['visits'])

    def test_riser_and_incident_status(self):
        self.s.set_riser_state(self.r,'closed')
        q = self.s.add_incident(self.b,'Test')
        self.assertEqual(self.s.snapshot()['summary']['open_incidents'],1)
        self.s.set_incident_status(q,'resolved')
        self.assertEqual(self.s.snapshot()['summary']['open_incidents'],0)
        self.assertEqual(self.s.snapshot()['summary']['closed_risers'],1)
        self.assertIn('incident.status_changed',[e['kind'] for e in self.s.snapshot()['events']])

    def test_demo(self):
        s=Store(Path(self.tmp.name)/'demo.sqlite3')
        load_demo(s,Path(__file__).parents[1]/'examples'/'demo.json')
        self.assertEqual(s.snapshot()['summary'],{'buildings':2,'open_incidents':1,'closed_risers':1,'remaining_visits':1})
        with self.assertRaises(ValueError): load_demo(s,Path(__file__).parents[1]/'examples'/'demo.json')

    def test_export_serializable(self):
        self.assertEqual(json.loads(json.dumps(self.s.snapshot()))['risers'][0]['units'],[1,5,9])
