# NightWalker

Machine learning-based pedestrian flow prediction and nighttime walking route recommendation in Seoul.

EL 2006 Introduction to Machine Learning Final Project

## Project Structure

```text
NightWalker/
├── README.md
├── requirements.txt
├── paper.tex
├── data/                         # Raw datasets
├── modeling/
│   ├── Final_Model_Analysis.ipynb # Training and evaluation
│   └── Final_Visualization.ipynb  # Report figures
├── service/
│   ├── app.py                    # Web server
│   ├── prepare.py                # Spatial preprocessing
│   ├── router.py                 # Route optimization
│   ├── place_search.py            # Place and address search
│   ├── build_place_index.py       # Local search index
│   ├── smoke_test.py              # Service tests
│   ├── assets/                   # Model, forecasts and spatial data
│   └── web/                      # User interface
├── media/                        # Generated figures
└── results/                      # Evaluation results
```

## Installation

Python 3.8 (64-bit), with package versions specified in `requirements.txt`.

```powershell
conda create -n nightwalker python=3.8 -y
conda activate nightwalker
python -m pip install "pip<25.1"
python -m pip install --only-binary=:all: pywinpty==2.0.13  # Windows only
python -m pip install -r requirements.txt
python -m pip check
```

The supplied results were originally generated with Python 3.13.5, NumPy 2.3.5, pandas 2.2.3, SciPy 1.17.0, scikit-learn 1.8.0, and LightGBM 4.6.0. The original experiment versions are recorded in `results/protocol.json`; full reproduction under Python 3.8 has not been independently verified.

## Run the Service

From the project root:

```powershell
python service/app.py
```

Open [http://127.0.0.1:8501](http://127.0.0.1:8501).

- **Forecast Map:** select date, time, model and district to view sensor-level predictions 30 minutes ahead.
- **Route Planner:** select endpoints on the map or search by location; compare shortest, activity-first, designated-first and balanced routes.

The supplied assets allow the service to run without raw data or retraining. Local search requires no API key. Street map tiles require internet access.

For optional Kakao place and address search, obtain a REST API key from [Kakao Developers](https://developers.kakao.com/) and set it before starting the server:

```powershell
$env:KAKAO_REST_API_KEY = "YOUR_REST_API_KEY"
python service/app.py
```

## Datasets

Place the following original files in `data/`. Keep the SHP files compressed.

| File | Source |
|---|---|
| 스마트서울 도시데이터 센서(S-DoT) 유동인구 측정 정보(1).csv | [OA-15964](https://data.seoul.go.kr/dataList/OA-15964/S/1/datasetView.do) |
| 서울시 도시데이터 센서(S-DoT) 유동인구 설치 위치정보_251113.xlsx | [OA-15964](https://data.seoul.go.kr/dataList/OA-15964/S/1/datasetView.do) |
| 서울시 안심귀갓길 경로(2).csv | [OA-21695](https://data.seoul.go.kr/dataList/OA-21695/S/1/datasetView.do) |
| 서울시 자치구별 도보 네트워크 공간정보.csv | [OA-21208](https://data.seoul.go.kr/dataList/OA-21208/S/1/datasetView.do) |
| 안심귀갓길 경로 데이터_SHP.zip | [OA-21695](https://data.seoul.go.kr/dataList/OA-21695/S/1/datasetView.do) |
| 안심귀갓길 안전시설물 통합데이터_SHP.zip | [OA-21696](https://data.seoul.go.kr/dataList/OA-21696/S/1/datasetView.do) |

Measurement period: September 28–October 31, 2026. Original file checksums are recorded in `results/data_manifest.json`. Exact reproduction requires the same data snapshots. If using `dataset/` instead of `data/`, update the notebook's `base` path and the `--data` argument below accordingly.

## Reproduce the Results

Run `modeling/Final_Model_Analysis.ipynb` (Run All), then execute:

```powershell
python service/prepare.py --data data
python service/smoke_test.py
```

Run `modeling/Final_Visualization.ipynb` (Run All) to generate the report figures. The visualization notebook uses saved results and does not retrain the models.

## Outputs

| Path | Contents |
|---|---|
| `results/validation_metrics.csv` | Model selection |
| `results/test_metrics.csv` | Model performance |
| `results/daily_night_metrics.csv` | Daily performance variation |
| `results/errors_by_*.csv` | Error analysis |
| `results/example_route_comparison.csv` | Route comparison |
| `media/` | Report figures |
| `service/assets/lightgbm_model.txt` | Trained LightGBM model |
| `service/assets/forecasts.npz` | Cached weekly forecasts |
| `service/assets/model_manifest.json` | Model and asset metadata |
| `service/assets/network.npz` | Prepared pedestrian network |

## Limitations

Predictions represent typical weekly pedestrian activity at sensor locations, not live observations. Sensor coverage is limited; unsupported road segments are not treated as zero pedestrian flow. Route recommendations do not establish personal safety or current road accessibility.
