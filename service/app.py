from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse,parse_qs
import json, argparse, mimetypes
from router import NightWalk, BASE, ASSETS
from place_search import PlaceSearch

class Handler(BaseHTTPRequestHandler):
    def send(self,status,body,ctype):
        self.send_response(status); self.send_header('Content-Type',ctype); self.send_header('Content-Length',str(len(body))); self.end_headers(); self.wfile.write(body)
    def js(self,status,obj): self.send(status,json.dumps(obj,ensure_ascii=False,allow_nan=False).encode('utf-8'),'application/json; charset=utf-8')
    def do_GET(self):
        p=urlparse(self.path); q=parse_qs(p.query)
        try:
            if p.path=='/api/roads': return self.js(200,engine.roads(*[float(q[k][0]) for k in ['south','west','north','east','zoom']]))
            if p.path=='/api/search/config': return self.js(200,{'kakao_enabled':bool(searcher.key)})
            if p.path=='/api/summary': return self.js(200,engine.summary)
            if p.path=='/api/sensors': return self.js(200,engine.sensors_at(q.get('request',['2026-12-06T21:00'])[0],q.get('method',[engine.manifest['default_method']])[0]))
            files={'/':BASE/'web/index.html','/index.html':BASE/'web/index.html','/app.js':BASE/'web/app.js','/offline-map.js':BASE/'web/offline-map.js','/style.css':BASE/'web/style.css','/safe_routes.geojson':ASSETS/'safe_routes.geojson','/facilities.geojson':ASSETS/'facilities.geojson'}
            if p.path not in files: return self.send(404,b'Not found','text/plain')
            f=files[p.path]; self.send(200,f.read_bytes(),mimetypes.guess_type(f)[0] or 'application/json')
        except Exception as e: self.js(400,{'error':str(e)})
    def do_POST(self):
        path=urlparse(self.path).path
        if path not in ('/api/route','/api/search'): return self.send(404,b'Not found','text/plain')
        try:
            n=int(self.headers.get('Content-Length','0'))
            if n<=0 or n>20000: raise ValueError('Invalid request size.')
            q=json.loads(self.rfile.read(n))
            if path=='/api/search': return self.js(200,searcher.search(q.get('query',''),q.get('online') is True))
            self.js(200,engine.plan(q['origin'],q['destination'],q['request'],q.get('method',engine.manifest['default_method']),q.get('radius',200),q.get('alpha',2),q.get('beta',2),q.get('detour',1.5)))
        except Exception as e: self.js(400,{'error':str(e)})

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--port',type=int,default=8501); args=p.parse_args(); engine=NightWalk(); searcher=PlaceSearch(engine,ASSETS); print(f'NightWalk Seoul: http://127.0.0.1:{args.port}',flush=True); ThreadingHTTPServer(('127.0.0.1',args.port),Handler).serve_forever()
