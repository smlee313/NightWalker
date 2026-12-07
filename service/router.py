from pathlib import Path
from datetime import datetime, timedelta
import json
import hashlib
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra, connected_components
from scipy.spatial import cKDTree
from pyproj import Transformer
import shapely as sh

BASE=Path(__file__).resolve().parent
ASSETS=BASE/'assets'
TO_M=Transformer.from_crs(4326,5179,always_xy=True)

class NightWalk:
    def __init__(self):
        with np.load(ASSETS/'network.npz') as z:
            self.__dict__.update({k:z[k] for k in z.files})
        with np.load(ASSETS/'forecasts.npz') as z:
            self.forecasts={k:z[k] for k in z.files}
        self.sensors=pd.read_csv(ASSETS/'sensors.csv',encoding='utf-8-sig')
        self.sensors=self.sensors.where(pd.notna(self.sensors),None)
        self.routes=json.loads((ASSETS/'safe_routes.geojson').read_text(encoding='utf-8'))
        self.facilities=json.loads((ASSETS/'facilities.geojson').read_text(encoding='utf-8'))
        self.summary=json.loads((ASSETS/'summary.json').read_text(encoding='utf-8'))
        self.manifest=json.loads((ASSETS/'model_manifest.json').read_text(encoding='utf-8'))
        for name, expected in self.manifest['files'].items():
            if hashlib.sha256((ASSETS/name).read_bytes()).hexdigest()!=expected:
                raise ValueError(f'Forecast asset integrity failure: {name}. Run the modeling notebook again.')
        if self.summary.get('sensor_signature')!=self.manifest['sensor_signature']:
            raise ValueError('Network and forecast sensor metadata differ. Run service/prepare.py.')
        if hashlib.sha256((ASSETS/'network.npz').read_bytes()).hexdigest()!=self.summary.get('network_sha256'):
            raise ValueError('Network asset integrity failure. Run service/prepare.py.')
        if any(self.forecasts[k].shape != (7,144,len(self.sensors)) for k in ('ml','historical')):
            raise ValueError('Forecast shape mismatch.')
        self.summary.update({k:self.manifest[k] for k in ('ml_model','historical_model','default_method','training_rows')})
        self.n=len(self.coords)
        self.edge_min=np.minimum.reduceat(self.flat,self.offsets[:-1],axis=0); self.edge_max=np.maximum.reduceat(self.flat,self.offsets[:-1],axis=0)
        self.group_end=np.r_[self.groups[1:],len(self.u)]
        self.rows=np.r_[self.a,self.b]; self.cols=np.r_[self.b,self.a]
        self.short_edges=self.choose_edges(self.length)
        self.short_graph=self.graph(self.length[self.short_edges])
        _,self.components=connected_components(self.short_graph,directed=False)
        self.degree=np.asarray(self.short_graph.getnnz(axis=1))
        self.active=np.flatnonzero(self.degree>0)
        self.tree=cKDTree(self.xy[self.active])
        fc=np.array([x['geometry']['coordinates'] for x in self.facilities['features']]); self.fac_xy=np.column_stack(TO_M.transform(fc[:,0],fc[:,1])); self.fac_tree=sh.STRtree(sh.points(self.fac_xy))
        self.summary['network_components']=int(len(np.unique(self.components[self.active])))
        self.summary['largest_component_nodes']=int(np.bincount(self.components[self.active]).max())

    def roads(self,south,west,north,east,zoom):
        if not (south<north and west<east and 10<=zoom<=19): raise ValueError('Invalid map bounds.')
        mask=(self.edge_min[:,0]<=east)&(self.edge_max[:,0]>=west)&(self.edge_min[:,1]<=north)&(self.edge_max[:,1]>=south)
        ix=np.flatnonzero(mask)
        if len(ix)>9000:
            ix=ix[np.argpartition(self.length[ix],-9000)[-9000:]]
        lines=[self.flat[self.offsets[e]:self.offsets[e+1]][:,::-1].round(7).tolist() for e in ix]
        return {'lines':lines,'shown':len(lines),'total_in_view':int(mask.sum())}

    def choose_edges(self,w):
        # Sort only within groups by weight; stable link index breaks ties.
        ix=np.arange(len(w)); order=np.lexsort((ix,w,self.group_id)); return order[self.groups]

    def graph(self,w):
        return csr_matrix((np.r_[w,w],(self.rows,self.cols)),shape=(self.n,self.n))

    def snap(self,latlon):
        lat,lon=map(float,latlon)
        if not (37.40<=lat<=37.72 and 126.75<=lon<=127.23): raise ValueError('Select a point inside the Seoul network area.')
        dist,i=self.tree.query(TO_M.transform(lon,lat)); node=int(self.active[i])
        if dist>150: raise ValueError(f'No connected outdoor road node within 150 m ({dist:.0f} m). Choose another point.')
        return node,float(dist)

    def forecast(self,request,method):
        if method not in ('historical','ml'): raise ValueError('Unknown prediction method.')
        t=datetime.fromisoformat(request)
        if t.tzinfo is not None: raise ValueError('Enter Seoul local time without timezone offset.')
        t=t.replace(minute=t.minute//10*10,second=0,microsecond=0); target=t+timedelta(minutes=30)
        vals=self.forecasts[method][target.weekday(),target.hour*6+target.minute//10]
        return t,target,vals

    def sensors_at(self,request,method):
        t,target,vals=self.forecast(request,method)
        out=[]
        for i,row in self.sensors.iterrows():
            out.append({'id':int(row.sensor_id),'lat':float(row.latitude),'lon':float(row.longitude),'address':str(row.address),'district':str(row.district),'coverage':float(row.train_coverage),'prediction':float(vals[i]),'eligible':bool(row.train_coverage>=50)})
        return {'request':t.isoformat(timespec='minutes'),'target':target.isoformat(timespec='minutes'),'method':method,'sensors':out,'scale':float(self.forecasts['scale_'+method])}

    def reconstruct(self,graph,edges,start,end):
        dist,prev=dijkstra(graph,directed=False,indices=start,return_predecessors=True)
        if not np.isfinite(dist[end]): raise ValueError('No connected outdoor walking route exists between these nodes.')
        path=[end]
        while path[-1]!=start: path.append(int(prev[path[-1]]))
        path=path[::-1]; a=np.minimum(path[:-1],path[1:]); b=np.maximum(path[:-1],path[1:]); keys=self.a.astype('int64')*self.n+self.b; g=np.searchsorted(keys,a.astype('int64')*self.n+b)
        return path,edges[g]

    def features(self,path,edges,vals,radius):
        length=self.length[edges].astype(float); total=float(length.sum()); covered=self.distance[edges]<=radius; pred=vals[self.sensor[edges]].astype(float)
        chunks=[]; all_coords=[]
        for j,e in enumerate(edges):
            c=self.flat[self.offsets[e]:self.offsets[e+1]]
            x=self.coords[path[j]]
            if np.linalg.norm(c[0]-x)>np.linalg.norm(c[-1]-x): c=c[::-1]
            # Include network nodes so endpoints of connected links remain explicit.
            c=np.vstack([self.coords[path[j]],c,self.coords[path[j+1]]]); all_coords.extend(c.tolist())
            status=bool(covered[j]); rec={'type':'Feature','geometry':{'type':'LineString','coordinates':c.tolist()},'properties':{'covered':status,'estimated_count':float(pred[j]) if status else None,'sensor_id':int(self.sensors.iloc[self.sensor[e]].sensor_id) if status else None,'sensor_distance_m':float(self.distance[e]),'safe_overlap_pct':float(self.overlap[e]*100)}}; chunks.append(rec)
        projected=np.column_stack(TO_M.transform(np.asarray(all_coords)[:,0],np.asarray(all_coords)[:,1])); line=sh.LineString(projected); ids=self.fac_tree.query(line,predicate='dwithin',distance=20)
        covered_len=float(length[covered].sum()); count=float(np.dot(length[covered],pred[covered])/covered_len) if covered_len else None
        return {'distance_m':total,'covered_m':covered_len,'coverage_pct':100*covered_len/total,'estimated_count':count,'safe_overlap_m':float(np.dot(length,self.overlap[edges])),'safe_overlap_pct':float(100*np.dot(length,self.overlap[edges])/total),'facility_records_20m':int(len(ids)),'geometry':{'type':'FeatureCollection','features':chunks},'facility_ids':[str(self.facilities['features'][i]['properties']['id']) for i in ids]}

    def plan(self,origin,destination,request,method=None,radius=200,alpha=2.,beta=2.,detour=1.5):
        method=method or self.manifest['default_method']
        radius=float(radius); alpha=float(alpha); beta=float(beta); detour=float(detour)
        if radius not in (100,200,300) or not (0<=alpha<=5 and 0<=beta<=5 and 1<=detour<=2): raise ValueError('Invalid routing settings.')
        t,target,vals=self.forecast(request,method); start,ds=self.snap(origin); end,de=self.snap(destination)
        if start==end: raise ValueError('Origin and destination snap to the same road node.')
        if self.components[start]!=self.components[end]: raise ValueError('The selected points are on disconnected outdoor road networks.')
        p,e=self.reconstruct(self.short_graph,self.short_edges,start,end); shortest=self.features(p,e,vals,radius); shortest.update({'mode':'shortest','weight_factor':0.0,'detour_pct':0.0,'same_as_shortest':True}); results=[shortest]; edge_paths=[e]
        # No nearby reliable sensor means no evidence, not a prediction of zero people.
        known=self.distance<=radius; scaled=np.clip(vals[self.sensor]/max(float(self.forecasts['scale_'+method]),1.),0,1); activity_penalty=np.where(known,1-scaled,1.)
        for mode,a,b in [('activity',alpha,0),('designated',0,beta),('balanced',alpha,beta)]:
            chosen=None
            for factor in (1.,.5,.25,.125,0.):
                w=self.length*(1+factor*(a*activity_penalty+b*(1-self.overlap))); sel=self.choose_edges(w); g=self.graph(w[sel]); pp,ee=self.reconstruct(g,sel,start,end); dist=float(self.length[ee].sum())
                if dist<=shortest['distance_m']*detour+1e-3:
                    chosen=(pp,ee,factor); break
            pp,ee,factor=chosen; r=self.features(pp,ee,vals,radius); r.update({'mode':mode,'weight_factor':factor,'detour_pct':100*(r['distance_m']/shortest['distance_m']-1),'same_as_shortest':bool(np.array_equal(e,ee))}); results.append(r); edge_paths.append(ee)
        # Identify coincident paths without changing the optimization or its weights.
        groups=[]
        for i, route in enumerate(results):
            match=next((j for j, g in enumerate(groups) if np.array_equal(edge_paths[i], edge_paths[g[0]])), None)
            if match is None:
                match=len(groups); groups.append([])
            groups[match].append(i)
            route['path_id']=match+1
        for group in groups:
            for i in group:
                route=results[i]
                route['coincident_modes']=[results[j]['mode'] for j in group if j!=i]
                reasons=[]
                if route['mode']!='shortest':
                    if route['mode']=='activity' and alpha==0 or route['mode']=='designated' and beta==0 or route['mode']=='balanced' and alpha==0 and beta==0:
                        reasons.append('preference_disabled')
                    if route['weight_factor']==0 and not reasons:
                        reasons.append('distance_limit_fallback')
                    elif 0<route['weight_factor']<1:
                        reasons.append('distance_limit_reduced_weight')
                    if route['same_as_shortest'] and not reasons:
                        reasons.append('same_optimum_at_applied_weights')
                route['routing_notes']=reasons
        diagnostics={'unique_paths':len(groups),'all_routes_lack_sensor_evidence':all(r['covered_m']<=1e-6 for r in results),'all_routes_lack_designated_proximity':all(r['safe_overlap_m']<=1e-6 for r in results),'max_distance_ratio':detour}
        return {'request':t.isoformat(timespec='minutes'),'target':target.isoformat(timespec='minutes'),'method':method,'radius_m':radius,'origin_snap':self.coords[start][::-1].tolist(),'destination_snap':self.coords[end][::-1].tolist(),'origin_offset_m':ds,'destination_offset_m':de,'routes':results,'diagnostics':diagnostics,'notice':'Typical weekly forecast trained on Sep 28–Oct 18, 2026; not live pedestrian counts. Route-level counts are midpoint-based proxies only. No verified safety or access guarantee.'}
