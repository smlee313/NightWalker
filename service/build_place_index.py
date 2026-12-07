"""Optional: regenerate local neighborhood lookup from Seoul road CSV."""
from pathlib import Path
import argparse,json
import pandas as pd
import numpy as np
from router import NightWalk, ASSETS, TO_M

def main():
    p=argparse.ArgumentParser();p.add_argument('csv',type=Path);a=p.parse_args()
    engine=NightWalk()
    df=pd.read_csv(a.csv,encoding='cp949',usecols=['노드링크 유형','노드 WKT','시군구명','읍면동명'])
    n=df[df['노드링크 유형'].eq('NODE')].copy()
    xy=n['노드 WKT'].str.extract(r'POINT\s*\(\s*([\d.]+)\s+([\d.]+)\s*\)').astype(float)
    n['lon']=xy[0];n['lat']=xy[1];n=n.dropna(subset=['lon','lat','시군구명','읍면동명'])
    result=[]
    for (gu,dong),g in n.groupby(['시군구명','읍면동명']):
        m=g[['lat','lon']].median().to_numpy(); x,y=TO_M.transform(m[1],m[0]);dist,i=engine.tree.query([x,y]);node=engine.active[i]
        # Only include neighborhoods with a nearby outdoor graph node.
        if dist>150: continue
        lon,lat=engine.coords[node];result.append(dict(name=f'{gu} {dong}',aliases=f'서울 서울특별시 {gu} {dong}',lat=float(lat),lon=float(lon)))
    (ASSETS/'neighborhoods.json').write_text(json.dumps(result,ensure_ascii=False,indent=1),encoding='utf-8');print(len(result),'neighborhoods')
if __name__=='__main__':main()
