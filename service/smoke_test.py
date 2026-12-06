from router import NightWalk, ASSETS
import json
import pandas as pd
from pathlib import Path

n=NightWalk()
examples=json.loads((ASSETS/'examples.json').read_text(encoding='utf-8'))
rows=[]
for i,e in enumerate(examples,1):
    q={k:v for k,v in e.items() if k!='name'}
    for method in ['historical','ml']:
        q['method']=method
        r=n.plan(**q)
        assert len(r['routes'])==4
        short=r['routes'][0]['distance_m']
        for route in r['routes']:
            assert short-0.01<=route['distance_m']<=short*q['detour']+0.01
            assert 0<=route['coverage_pct']<=100.001
            assert 0<=route['safe_overlap_pct']<=100.001
            assert route['geometry']['features']
            rows.append({'example':i,'method':method,**{k:v for k,v in route.items() if k not in ['geometry','facility_ids']}})
        json.dumps(r,allow_nan=False)
    assert len(n.sensors_at(q['request'],'ml')['sensors'])==n.manifest['sensor_count']
result=pd.DataFrame(rows)
result.to_csv(Path(__file__).resolve().parent.parent/'results'/'example_route_comparison.csv',index=False)
print(result[['example','method','mode','distance_m','coverage_pct','safe_overlap_pct','estimated_count','facility_records_20m']].round(2).to_string(index=False))
# Compare every weekly forecast with the notebook's double-precision output.
import numpy as np
expected=pd.read_csv(Path(__file__).resolve().parent.parent/'results'/'service_weekly_forecasts.csv')
assert np.array_equal(expected.sensor_id.to_numpy().reshape(7,144,-1)[0,0],n.sensors.sensor_id.to_numpy())
for method in ['historical','ml']:
    diff=np.abs(expected[method].to_numpy()-n.forecasts[method].ravel()).max()
    assert diff < 1e-4, (method,diff)
    print(f'{method} maximum export rounding error: {diff:.8f}')
# Check the calendar rollover, request rounding, invalid location and identical endpoints.
_,target,_=n.forecast('2026-12-06T23:49','ml')
assert target.isoformat()=='2026-12-07T00:10:00'
for origin,destination in [([0,0],examples[0]['destination']),(examples[0]['origin'],examples[0]['origin'])]:
    try:
        n.plan(origin,destination,examples[0]['request'])
    except ValueError:
        pass
    else:
        raise AssertionError('Invalid route accepted')
print('Route and forecast smoke tests passed.')
