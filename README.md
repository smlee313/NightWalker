EL 2006 Introduction to Machine Learning

## 1. Structure

- `modeling/Final_Model_Analysis.ipynb`: Stage 2 EDA, chronological training, validation, test evaluation and forecast export.
- `service/`: local web app, routing, spatial preprocessing, and tests.
- `service/assets/`: prepared road graph, weekly predictions, sensor metadata, LightGBM booster and GeoJSON layers. The app does not train a model.
- `results/`: generated analysis tables, route comparisons and test outputs.
- `data/`, `media/` and `paper.tex` are deliberately excluded from this code archive. Add the original data files and paper separately; running the notebook regenerates `media/`.

## 2. Installation and immediate app launch

Tested environment: Python 3.13.5 and the package versions in `requirements.txt`. Use a fresh Python 3.13 environment to avoid pandas/NumPy conflicts. From the extracted project root:

```sh
python -m pip install -r requirements.txt
python service/app.py
```

Open http://127.0.0.1:8501. The prepared assets allow the app to run without raw data or model retraining. It uses a local canvas map of the supplied pedestrian network, not online map tiles. Click the map to select origin and destination, choose a request time and model, adjust weights, and compare routes. Use either example to reproduce the demonstrations. Ctrl+C stops the server. `--port 8502` changes the port if needed.

## 3. Reproduce the research and rebuild the app

Create `data/` in the project root and put the original six files in it (keep the filenames):

| File | Source |
|---|---|
| `스마트서울 도시데이터 센서(S-DoT) 유동인구 측정 정보(1).csv` | [OA-15964: pedestrian-flow measurements](https://data.seoul.go.kr/dataList/OA-15964/S/1/datasetView.do), Sep 28–Oct 31, 2026 |
| `서울시 도시데이터 센서(S-DoT) 유동인구 설치 위치정보_251113.xlsx` | [OA-15964: installation-location attachment](https://data.seoul.go.kr/dataList/OA-15964/S/1/datasetView.do) |
| `서울시 안심귀갓길 경로(2).csv` | [OA-21695: route inventory](https://data.seoul.go.kr/dataList/OA-21695/S/1/datasetView.do) |
| `서울시 자치구별 도보 네트워크 공간정보.csv` | [OA-21208: pedestrian network](https://data.seoul.go.kr/dataList/OA-21208/S/1/datasetView.do) |
| `안심귀갓길 경로 데이터_SHP.zip` | [OA-21695: route geometry attachment](https://data.seoul.go.kr/dataList/OA-21695/S/1/datasetView.do) |
| `안심귀갓길 안전시설물 통합데이터_SHP.zip` | [OA-21696: safety facilities geometry attachment](https://data.seoul.go.kr/dataList/OA-21696/S/1/datasetView.do) |

The last two ZIPs should remain compressed. Original data snapshots are not shipped in this code archive. `results/data_manifest.json` records their sizes and SHA-256 checksums to identify the exact input snapshots. The road CSV exceeds 50 MB; download the CSV from the listed source. If the portal's current dataset differs from the supplied historical snapshot, exact reproduction requires the original downloaded file.

Run the commands from the project root, in this order:

```sh
python -m jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=600 modeling/Final_Model_Analysis.ipynb
python service/prepare.py
python service/smoke_test.py
python service/app.py
```

Alternatively, open the notebook in Jupyter and use Run All, then execute the last three commands. The notebook locates the project root from either the root or `modeling/`. All graphs are saved to `media/`, all analysis tables to `results/`, and trained-model predictions to `service/assets/`. `prepare.py` only rebuilds spatial assets from the exported sensor metadata. It does not fit any model. Rebuild the network after any notebook run that changes sensor metadata. Stop any running app before rebuilding.

## 4. Modeling protocol

- Target: count in a 10-minute slot, 30 minutes after the request; training and testing use observed target slots, even when there is no reading at request time.
- Time boundaries: Oct 19 and Oct 26, 2026; end Nov 1, 2026. Request and target must remain in the same split. Sensor metadata and coverage are fitted from training observations. Baselines and model parameters are fitted on training only. Nighttime validation ranking (MAE tie-break) selects the baseline and ML model before the test pass.
- Models: historical weekday/hour and daytype/hour averages, Ridge, LightGBM (time-only, spatial, log and deeper variants). Conditional live experiment uses registration-time checks and is not used by the app.
- Evaluation: MAE, RMSE, sensor-macro MAE, pairwise ranking (actual ties excluded; predicted ties half credit), local pairs in the same district within 1 km, opportunity loss, daily and group error breakdowns. The earlier Stage 2 EDA covered the test period; the test is model-held-out, not entirely unseen.
- `model_manifest.json` identifies the exact fitted models and hashes of their exported files. `service_weekly_forecasts.csv` records the same predictions in double precision. The service uses the cached weekly profiles in float32 and checks the sensor order and network integrity. The default is selected by validation, not the test.

## 5. Routing protocol and limitations

Undirected graph from node/link IDs; indoor and subway-network links are excluded. Endpoints snap to a connected outdoor node within 150 m, with offsets excluded from lengths. Parallel links are retained. EPSG:5179 is used for distances. The nearest sensor with training coverage >=50% supplies a midpoint proxy within the chosen 100/200/300 m radius; unsupported edges are not counted as zero pedestrian flow. Official-route overlap is estimated with a 15 m buffer. Facilities are counted as source records within 20 m, not confirmed operational installations.

Dijkstra minimizes `length * (1 + alpha * activity_penalty + beta * (1 - safe_overlap))`. The activity penalty is `1 - clip(prediction / scale, 0, 1)` where supported, or 1 for missing evidence. Scale is the nighttime 95th percentile of the selected method's typical-week forecasts. Weights are reduced if needed to meet the detour limit; this is a heuristic rather than an exact constrained solver. The estimated count refers only to supported route length; all segments use a single request +30-minute forecast. Forecasts are weekly profiles, not live or holiday-specific observations. Neither pedestrian count nor infrastructure establishes personal safety, crime risk, or verified road accessibility. The data snapshots have different dates. The two chosen examples are demonstrations, not a representative route-level test set. No address search or turn-by-turn navigation is provided.

## 6. Outputs and verification

`results/test_metrics.csv`, `validation_metrics.csv`, `daily_night_metrics.csv`, `errors_by_*.csv`, `live_*_metrics.csv`, `split.csv`, `protocol.json`, `example_route_comparison.csv`, `network_summary.json`, and `service_weekly_forecasts.csv` contain results for the report. `service/smoke_test.py` checks both route examples, both forecast modes, maximum detour, valid geometry, sensor counts, weekly export agreement, invalid endpoints, and midnight rollover. The integrated version was run end to end with the original data, and its static resources, sensor endpoint and routing HTTP endpoints were checked locally. See `results/service_tests.txt` and `results/http_tests.txt`. The code is a local research prototype; no API key is required.
