from pathlib import Path
import argparse, json, zipfile, tempfile
import numpy as np
import pandas as pd
import shapely as sh
import geopandas as gpd
from scipy.spatial import cKDTree
from pyproj import Transformer
from hashlib import sha256
BASE=Path(__file__).resolve().parent
ROOT=BASE.parent
OUT=BASE/'assets'
TO_M=Transformer.from_crs(4326,5179,always_xy=True)

def read_shape(path):
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                suffix=Path(name).suffix.lower()
                if suffix in {'.shp','.dbf','.shx','.prj','.cpg'}: Path(tmp,'data'+suffix).write_bytes(z.read(name))
        return gpd.read_file(Path(tmp,'data.shp'),encoding='cp949').to_crs(4326)

def project(geom):
    def transform_coordinates(coords):
        x, y = TO_M.transform(coords[:, 0], coords[:, 1])
        return np.column_stack((x, y))

    return sh.transform(geom, transform_coordinates)

def build_network(src,meta):
    d=pd.read_csv(src/'서울시 자치구별 도보 네트워크 공간정보.csv',encoding='cp949',low_memory=False); n=d[d['노드링크 유형'].eq('NODE')].copy(); l=d[d['노드링크 유형'].eq('LINK')].copy(); points=sh.from_wkt(n['노드 WKT'].to_numpy(),on_invalid='ignore'); ok=~sh.is_missing(points)&~sh.is_empty(points); n=n[ok].reset_index(drop=True); points=points[ok]; coords=sh.get_coordinates(points); xy=np.column_stack(TO_M.transform(coords[:,0],coords[:,1])); ids=pd.Index(n['노드 ID'])
    l=l[(l['건물내'].fillna(0)!=1)&(l['지하철네트워크'].fillna(0)!=1)].copy(); u=ids.get_indexer(l['시작노드 ID']); v=ids.get_indexer(l['종료노드 ID']); lengths=pd.to_numeric(l['링크 길이'],errors='coerce').to_numpy(); lines=sh.from_wkt(l['링크 WKT'].to_numpy(),on_invalid='ignore'); ok=(u>=0)&(v>=0)&(u!=v)&np.isfinite(lengths)&(lengths>0)&~sh.is_missing(lines)&~sh.is_empty(lines)&(sh.get_type_id(lines)==1); u,v,lengths,lines=u[ok],v[ok],lengths[ok],lines[ok]
    order=np.lexsort((np.maximum(u,v),np.minimum(u,v))); u,v,lengths,lines=u[order],v[order],lengths[order],lines[order]; a=np.minimum(u,v); b=np.maximum(u,v); groups=np.flatnonzero(np.r_[True,(a[1:]!=a[:-1])|(b[1:]!=b[:-1])]); group_id=np.repeat(np.arange(len(groups)),np.diff(np.r_[groups,len(u)])); mlines=project(lines); mid=sh.get_coordinates(sh.line_interpolate_point(mlines,.5,normalized=True)); sensor_xy=np.column_stack(TO_M.transform(meta.longitude.to_numpy(),meta.latitude.to_numpy())); eligible=np.flatnonzero(meta.train_coverage.to_numpy()>=50); dist,si=cKDTree(sensor_xy[eligible]).query(mid); si=eligible[si]
    routes=read_shape(src/'안심귀갓길 경로 데이터_SHP.zip'); facilities=read_shape(src/'안심귀갓길 안전시설물 통합데이터_SHP.zip'); polygons=sh.buffer(project(routes.geometry.to_numpy()),15); pairs=sh.STRtree(polygons).query(mlines,predicate='intersects'); overlap=np.zeros(len(lines),dtype=np.float32)
    for k,ix in pd.Series(pairs[1]).groupby(pairs[0]):
        g=sh.union_all(polygons[ix.to_numpy()]); overlap[k]=min(1.,sh.length(sh.intersection(mlines[k],g))/max(sh.length(mlines[k]),1e-8))
    flat,ix=sh.get_coordinates(lines,return_index=True); offsets=np.r_[0,np.cumsum(np.bincount(ix,minlength=len(lines)))]; np.savez_compressed(OUT/'network.npz',coords=coords,xy=xy,u=u.astype('int32'),v=v.astype('int32'),length=lengths.astype('float32'),a=a[groups].astype('int32'),b=b[groups].astype('int32'),groups=groups.astype('int32'),group_id=group_id.astype('int32'),flat=flat,offsets=offsets.astype('int32'),sensor=si.astype('int16'),distance=dist.astype('float32'),overlap=overlap)
    routes=routes[['안심귀갓_3','안심귀갓_4','시군구명','세부위치','geometry']].rename(columns={'안심귀갓_3':'id','안심귀갓_4':'name','시군구명':'district','세부위치':'description'}); facilities=facilities[['시설물 ID','시설코드','설치대수','geometry']].rename(columns={'시설물 ID':'id','시설코드':'code','설치대수':'count'}); (OUT/'safe_routes.geojson').write_text(routes.to_json(ensure_ascii=False),encoding='utf-8'); (OUT/'facilities.geojson').write_text(facilities.to_json(ensure_ascii=False),encoding='utf-8')
    summary={'raw_nodes':int(len(n)),'raw_links':int((d['노드링크 유형']=='LINK').sum()),'usable_links':len(u),'unique_pairs':len(groups),'safe_routes':len(routes),'facilities':len(facilities),'eligible_sensors':len(eligible),'total_sensors':len(meta),'covered_length_pct_200m':float(100*lengths[dist<=200].sum()/lengths.sum()),'safe_buffer_length_pct':float(100*np.dot(lengths,overlap)/lengths.sum()),'safe_buffer_m':15,'coverage_threshold_pct':50}; (OUT/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8'); print(summary,flush=True)

def sensor_signature(d):
    keys = d[['sensor_id','latitude','longitude','train_coverage']].copy()
    return sha256(keys.to_csv(index=False,float_format='%.8f').encode()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description='Build road assets using exported notebook models; no retraining.')
    parser.add_argument('--data', type=Path, default=ROOT/'dataset')
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    manifest_file = OUT/'model_manifest.json'
    if not manifest_file.exists():
        raise FileNotFoundError('Run modeling/Final_Model_Analysis.ipynb before preparing the network.')
    manifest = json.loads(manifest_file.read_text(encoding='utf-8'))
    for name, expected in manifest['files'].items():
        if sha256((OUT/name).read_bytes()).hexdigest() != expected:
            raise ValueError(f'Forecast asset integrity failure: {name}. Rerun the notebook.')
    meta = pd.read_csv(OUT/'sensors.csv')
    if sensor_signature(meta) != manifest['sensor_signature']:
        raise ValueError('Sensor order or metadata mismatch.')
    build_network(args.data, meta)
    summary_file = OUT/'summary.json'
    summary = json.loads(summary_file.read_text(encoding='utf-8'))
    summary['sensor_signature'] = sensor_signature(meta)
    summary['network_sha256'] = sha256((OUT/'network.npz').read_bytes()).hexdigest()
    summary_file.write_text(json.dumps(summary, indent=2), encoding='utf-8')
    (ROOT/'results').mkdir(exist_ok=True)
    (ROOT/'results'/'network_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')


if __name__ == '__main__':
    main()
