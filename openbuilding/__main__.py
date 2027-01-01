"""Run a local-only, no-dependency maintenance dashboard."""
import argparse
import json
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
from .store import Store
from .demo import load_demo

ACTIONS = {'building': 'add_building', 'passport': 'set_passport', 'riser': 'add_riser', 'riser-state': 'set_riser_state', 'incident': 'add_incident', 'incident-status': 'set_incident_status', 'inspection': 'add_inspection', 'visit': 'record_visit'}


def handler(store):
    class Handler(BaseHTTPRequestHandler):
        def send_data(self, code, data, content_type='application/json; charset=utf-8', export=False):
            self.send_response(code)
            self.send_header('Content-Type',content_type)
            self.send_header('Content-Length',str(len(data)))
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('X-Frame-Options','DENY')
            self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
            if export: self.send_header('Content-Disposition','attachment; filename="openbuilding-export.json"')
            self.end_headers()
            self.wfile.write(data)
        def respond(self, code, data, export=False):
            self.send_data(code,json.dumps(data,ensure_ascii=False).encode(),export=export)
        def local_host(self):
            # Refuse DNS rebinding and cross-origin requests, including localhost aliases.
            host = self.headers.get('Host','')
            allowed = {'127.0.0.1:'+str(self.server.server_port), 'localhost:'+str(self.server.server_port)}
            origin = self.headers.get('Origin')
            return host in allowed and (not origin or origin == 'http://'+host)
        def do_GET(self):
            if not self.local_host(): return self.respond(403,{'error':'Local host required'})
            path = urlparse(self.path).path
            if path == '/': return self.send_data(200,Path(__file__).with_name('index.html').read_bytes(),'text/html; charset=utf-8')
            if path in ('/api/state','/api/export'): return self.respond(200,store.snapshot(),export=path=='/api/export')
            return self.respond(404,{'error':'Not found'})
        def do_POST(self):
            if not self.local_host(): return self.respond(403,{'error':'Local host required'})
            path = urlparse(self.path).path
            action = ACTIONS.get(path.removeprefix('/api/')) if path.startswith('/api/') else None
            if not action: return self.respond(404,{'error':'Unknown action'})
            try:
                length = int(self.headers.get('Content-Length','0'))
                if not 1 <= length <= 65536 or self.headers.get_content_type() != 'application/json': raise ValueError('Expected JSON request up to 64 KiB')
                payload = json.loads(self.rfile.read(length))
                if not isinstance(payload,dict): raise ValueError('Expected JSON object')
                i = getattr(store,action)(**payload)
                self.respond(200,{'ok':True,'id':i})
            except (ValueError,TypeError,sqlite3.IntegrityError,UnicodeDecodeError) as e:
                self.respond(400,{'error':str(e)})
    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db',default='openbuilding.sqlite3')
    parser.add_argument('--demo',metavar='JSON',help='Load fictional demo data into an empty database')
    parser.add_argument('--port',type=int,default=8765)
    args = parser.parse_args()
    store = Store(args.db)
    if args.demo: load_demo(store,args.demo)
    with ThreadingHTTPServer(('127.0.0.1',args.port),handler(store)) as server:
        print(f'OpenBuilding: http://127.0.0.1:{server.server_port}',flush=True)
        try: server.serve_forever()
        except KeyboardInterrupt: pass

if __name__ == '__main__': main()
