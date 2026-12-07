"""Local gazetteer and optional Kakao Local lookup. No routing changes."""
import json
import math
import os
import re
import unicodedata
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def norm(s):
    return re.sub(r'[^\w]', '', unicodedata.normalize('NFKC', str(s)).casefold())


class PlaceSearch:
    def __init__(self, engine, assets):
        self.engine = engine
        self.key = os.environ.get('KAKAO_REST_API_KEY', '').strip()
        self.local = []
        for row in engine.sensors.itertuples():
            self.add(str(row.address), 'S-DoT sensor '+str(row.sensor_id), row.latitude, row.longitude, 'Sensor address', str(row.district)+' '+str(row.dong)+' '+str(row.sensor_id))
        for f in engine.routes['features']:
            p = f['properties']; g = f['geometry']; lines = [g['coordinates']] if g['type']=='LineString' else g['coordinates'] if g['type']=='MultiLineString' else []
            if not lines: continue
            line=max(lines,key=len); lon,lat=line[len(line)//2][:2]
            title=str(p.get('description') or p.get('name') or p.get('id'))
            self.add(title,str(p.get('district',''))+' · '+str(p.get('name','')),lat,lon,'Designated-route point',p.get('id',''))
        path=assets/'neighborhoods.json'
        if path.exists():
            for p in json.loads(path.read_text(encoding='utf-8')):
                self.add(p['name'],'Neighborhood representative road point',p['lat'],p['lon'],'Neighborhood',p.get('aliases',''))

    def add(self,name,address,lat,lon,source,aliases=''):
        if not name or name=='nan': return
        self.local.append(dict(name=name,address=address,lat=float(lat),lon=float(lon),source=source,_key=norm(name+' '+address+' '+str(aliases)),_name=norm(name)))

    def checked(self,items):
        result=[]; seen=set()
        for item in items:
            p={k:v for k,v in item.items() if not k.startswith('_')}
            try:
                node,dist=self.engine.snap([p['lat'],p['lon']]); p['snap_m']=round(dist,1); p['routable']=True
            except (ValueError, TypeError):
                p['routable']=False; p['snap_m']=None
            key=(p['name'],round(p['lat'],5),round(p['lon'],5))
            if key in seen: continue
            seen.add(key); result.append(p)
        return result[:12]

    def search(self,query,online=False):
        q=' '.join(str(query).split())
        if not 2<=len(q)<=120: raise ValueError('Enter 2–120 characters to search.')
        m=re.fullmatch(r'\s*([+-]?\d+(?:\.\d+)?)\s*[, ]\s*([+-]?\d+(?:\.\d+)?)\s*',q)
        if m:
            lat,lon=map(float,m.groups())
            if not (math.isfinite(lat) and math.isfinite(lon) and 37.4<=lat<=37.72 and 126.75<=lon<=127.23): raise ValueError('Coordinates must be inside the Seoul network extent (latitude, longitude).')
            return dict(results=self.checked([dict(name=q,address='Entered coordinates',lat=lat,lon=lon,source='Coordinates')]),online=False,notice='Coordinate lookup')
        key=norm(q); tokens=[norm(t) for t in q.split() if norm(t)]
        if not key: raise ValueError('Enter a place name or address.')
        matched=[p for p in self.local if key in p['_key'] or all(t in p['_key'] for t in tokens)]
        matched.sort(key=lambda p:(p['_name']!=key,not p['_name'].startswith(key),len(p['_name'])))
        local=self.checked(matched[:30]); notice='Local Seoul Open Data matches.'
        if online:
            if not self.key: return dict(results=local,online=False,notice='Kakao REST API key not configured; showing local results.')
            try:
                found=[]
                for kind in ('keyword','address'):
                    params={'query':q,'size':10}
                    if kind=='keyword': params['rect']='126.75,37.40,127.23,37.72'
                    req=Request('https://dapi.kakao.com/v2/local/search/'+kind+'.json?'+urlencode(params),headers={'Authorization':'KakaoAK '+self.key,'Accept':'application/json'})
                    with urlopen(req,timeout=5) as res: docs=json.load(res)['documents']
                    for d in docs:
                        lat,lon=float(d['y']),float(d['x']); address=d.get('road_address_name') or d.get('address_name','')
                        if not (37.4<=lat<=37.72 and 126.75<=lon<=127.23): continue
                        found.append(dict(name=d.get('place_name') or d.get('address_name') or q,address=address,lat=lat,lon=lon,source='Kakao Local'))
                return dict(results=self.checked(found+local),online=True,notice='Kakao Local + Seoul Open Data. Search coordinates only; routing uses the local graph.')
            except Exception:
                notice='Kakao lookup unavailable (check internet, key and API permissions). Showing local matches.'
        return dict(results=local,online=False,notice=notice)
