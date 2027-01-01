"""Exercise the request handler with in-memory streams, even in network sandboxes."""
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from openbuilding.store import Store
from openbuilding.__main__ import handler

class HTTPTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store=Store(Path(self.tmp.name)/'test.sqlite3')
    def request(self,method,path,body=None,headers=None):
        h={'Host':'127.0.0.1:8765'};h.update(headers or {})
        payload=b'' if body is None else json.dumps(body).encode()
        if body is not None: h.update({'Content-Type':'application/json','Content-Length':str(len(payload))})
        raw=(f'{method} {path} HTTP/1.1\r\n'+''.join(f'{k}: {v}\r\n' for k,v in h.items())+'\r\n').encode()+payload
        output=io.BytesIO()
        class InMemory(handler(self.store)):
            def setup(self): self.rfile=io.BytesIO(raw);self.wfile=output
            def finish(self): pass
            def log_message(self,*args): pass
        InMemory(None,('127.0.0.1',0),SimpleNamespace(server_port=8765))
        head,body=output.getvalue().split(b'\r\n\r\n',1)
        lines=head.decode().split('\r\n')
        return int(lines[0].split()[1]),body,dict(line.split(': ',1) for line in lines[1:])
    def test_dashboard_and_state(self):
        self.assertEqual(self.request('GET','/')[0],200)
        self.assertEqual(self.request('POST','/api/building',{'name':'Fictional','location':'','floors':2,'units':4})[0],200)
        status,body,_=self.request('GET','/api/state');self.assertEqual(status,200);self.assertEqual(len(json.loads(body)['buildings']),1)
        self.assertIn('attachment',self.request('GET','/api/export')[2]['Content-Disposition'])
    def test_invalid_and_cross_origin(self):
        self.assertEqual(self.request('GET','/',headers={'Host':'evil.example'})[0],403)
        self.assertEqual(self.request('POST','/api/building',{},headers={'Origin':'https://evil.example'})[0],403)
        self.assertEqual(self.request('POST','/api/building',{})[0],400)
        self.assertEqual(self.request('POST','/api/not-an-action',{})[0],404)
