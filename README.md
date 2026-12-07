# NightWalker

Machine learning-based pedestrian flow prediction and nighttime walking route recommendation in Seoul.

EL 2006 Introduction to Machine Learning

## Project Structure

```text
NightWalker/
├── README.md
├── requirements.txt
├── paper.tex
├── dataset/
├── modeling/
│   ├── Final_Model_Analysis.ipynb
│   ├── Final_Visualization.ipynb
│   └── Final_Additional_Analysis.ipynb
├── service/
│   ├── app.py
│   ├── prepare.py
│   ├── router.py
│   ├── place_search.py
│   ├── build_place_index.py
│   ├── smoke_test.py
│   ├── assets/
│   └── web/
├── results/
└── media/
```

## Installation

Python 3.8 (64-bit) compatibility environment, on Windows:

```powershell
conda create -n nightwalker python=3.8 -y
conda activate nightwalker
python -m pip install "pip<25.1"
python -m pip install --only-binary=:all: pywinpty==2.0.13
python -m pip install -r requirements.txt
python -m pip check
```

Package versions are pinned in `requirements.txt`. The report reanalysis was executed with Python 3.13.5, NumPy 2.3.5, pandas 2.2.3, scikit-learn 1.8.0, and LightGBM 4.6.0. The original experiment also used SciPy 1.17.0. See `results/protocol.json` and `results/reanalysis_protocol.json` for recorded experiment versions. Exact numerical reproduction under Python 3.8 has not been independently verified.

## Run the Service

From the project root:

```powershell
python service/app.py
```

Open [http://127.0.0.1:8501](http://127.0.0.1:8501).

- **Forecast Map:** visualize 30-minute-ahead sensor predictions by time, model and district.
- **Route Planner:** compare shortest, activity-first, designated-first and balanced routes.

The prepared service assets allow execution without retraining. Local search works without an API key. Street map tiles require internet access. Optional [Kakao Local](https://developers.kakao.com/docs/ko/local/dev-guide) search requires a REST API key set as an environment variable before starting the server:

```powershell
$env:KAKAO_REST_API_KEY = "YOUR_REST_API_KEY"
python service/app.py
```

Do not include API keys in submitted files.

## Datasets

Place the original files in `dataset/`. Keep the SHP archives compressed.

| File | Source |
|---|---|
| 스마트서울 도시데이터 센서(S-DoT) 유동인구 측정 정보(1).csv | [OA-15964](https://data.seoul.go.kr/dataList/OA-15964/S/1/datasetView.do) |
| 서울시 도시데이터 센서(S-DoT) 유동인구 설치 위치정보_251113.xlsx | [OA-15964](https://data.seoul.go.kr/dataList/OA-15964/S/1/datasetView.do) |
| 서울시 안심귀갓길 경로(2).csv | [OA-21695](https://data.seoul.go.kr/dataList/OA-21695/S/1/datasetView.do) |
| 서울시 자치구별 도보 네트워크 공간정보.csv | [OA-21208](https://data.seoul.go.kr/dataList/OA-21208/S/1/datasetView.do) |
| 안심귀갓길 경로 데이터_SHP.zip | [OA-21695](https://data.seoul.go.kr/dataList/OA-21695/S/1/datasetView.do) |
| 안심귀갓길 안전시설물 통합데이터_SHP.zip | [OA-21696](https://data.seoul.go.kr/dataList/OA-21696/S/1/datasetView.do) |

Measurement period: September 28–October 31, 2026. Use the original data snapshots for exact reproduction; see `results/data_manifest.json`. The pedestrian network CSV exceeds 50 MB and requires a download script in the final supplementary submission under the project guide. This README does not provide that script.

## Reproduce the Report

Run from the project root. If using `data/` instead of `dataset/`, set the main notebook's data path and the `--data` argument accordingly. `Final_Additional_Analysis.ipynb` detects either folder automatically.

1. Run all cells in `modeling/Final_Model_Analysis.ipynb` to reproduce EDA, training, validation, test evaluation and model export.
2. Prepare the road network and run service tests:

   ```powershell
   python service/prepare.py --data dataset
   python service/smoke_test.py
   ```

3. Run all cells in `modeling/Final_Visualization.ipynb` (with the revised Section 9 cell) to generate the original report figures and four-route comparison.
4. Run all cells in `modeling/Final_Additional_Analysis.ipynb` to reproduce the 11-model comparison, feature ablations, 10,000-draw paired date-block bootstrap, and normalized error analysis. This notebook requires only the S-DoT measurement CSV and sensor-location XLSX. It does not replace the original trained models or service assets.
5. Compile `paper.tex` with pdfLaTeX twice, or upload it with `media/` to Overleaf.

The report distinguishes the original evaluation from the fixed-protocol post-hoc reanalysis. The latter reuses the original test period and is not an independent test. Report comparison tables and additional-analysis figures use the consistent reanalysis results.

## Outputs

| Path | Contents |
|---|---|
| `results/validation_metrics.csv`, `test_metrics.csv` | Original model evaluation |
| `results/daily_night_metrics.csv`, `errors_by_*.csv` | Original error analysis |
| `results/example_route_comparison.csv`, `route_spatial_audit.csv` | Original route evaluation and spatial audit |
| `results/four_route_preferences.csv`, `four_route_pairwise_difference.csv`, `four_route_case.json` | Fixed four-route demonstration |
| `results/reanalysis_split.csv`, `reanalysis_validation.csv`, `reanalysis_test.csv` | Reanalysis partitions and model results |
| `results/reanalysis_daily.csv`, `reanalysis_bootstrap.csv` | Daily variability and bootstrap intervals |
| `results/reanalysis_error_*.csv` | Hour, coverage, count, district and reporting-group errors |
| `results/reanalysis_protocol.json` | Reanalysis environment and random seed |
| `media/01_*` through `media/29_*` | Original figures and updated route map |
| `media/30_reanalysis_daily.*`, `31_reanalysis_hourly.*` | Additional report figures (PNG/PDF) |
| `service/assets/` | Fitted model, cached forecasts and prepared spatial network |

## Limitations

Forecasts represent typical weekly activity at observed sensor locations, not live pedestrian counts. Only 2.62% of the prepared outdoor road length is supported by eligible sensors within 200 m. Missing sensor evidence is not zero pedestrian flow, and route recommendations do not establish personal safety or current road accessibility.
