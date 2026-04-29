"""
AirSense PM2.5 Forecasting Service — FastAPI Application.

Lokal starten:
    uvicorn app:app --host 0.0.0.0 --port 8000 --reload

Docker:
    docker build -t airsense:latest .
    docker run -p 8000:8000 airsense:latest

Test:
    curl -X POST http://localhost:8000/forecast/pm25 \\
         -H "Content-Type: application/json" \\
         -d @example_request.json
"""
from __future__ import annotations
import os
import time
from datetime import datetime, timezone, timedelta
from typing import Literal, Optional

import requests
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from model_service import ForecastService

# === Service-Initialisierung ===
service = ForecastService(model_path='../data/processed/lgb_model.pkl')

app = FastAPI(
    title='AirSense PM2.5 Forecasting Service',
    description='24-Stunden-Prognose für PM2.5 mit operativ konfigurierbarer Klassifikations-Schwelle.',
    version='1.3.0',
)

# CORS für lokales Frontend (file:// und http://localhost:*)
app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],   # Demo-Modus; produktiv auf eigene Domain einschränken
    allow_methods=['*'],
    allow_headers=['*'],
)


# === Request/Response-Schema ===
class FeatureVector(BaseModel):
    PM25: float = Field(..., description='Aktueller PM2.5 [µg/m³]')
    PM10: float
    CO: float
    NO2: float
    SO2: float
    O3: float
    TEMP: float = Field(..., description='Temperatur [°C]')
    PRES: float = Field(..., description='Druck [hPa]')
    DEWP: float = Field(..., description='Taupunkt [°C]')
    RAIN: float = Field(..., ge=0)
    WSPM: float = Field(..., ge=0, description='Windgeschwindigkeit [m/s]')
    wd: Literal['N','NNE','NE','ENE','E','ESE','SE','SSE',
                'S','SSW','SW','WSW','W','WNW','NW','NNW']


class ForecastRequest(BaseModel):
    station_id: str = Field(..., description='Stations-Identifier')
    timestamp_utc: datetime
    features: FeatureVector
    classification_threshold: float = Field(
        51.1, ge=10, le=200,
        description='Schwellenwert für Klassifikation [µg/m³]; Default = F2-optimal',
    )


class Classification(BaseModel):
    threshold_ug_m3: float
    exceedance_predicted: bool
    recall_at_threshold: float


class ForecastResponse(BaseModel):
    station_id: str
    forecast_for_utc: datetime
    pm25_prediction: float
    pm25_confidence_interval_95: tuple[float, float]
    classification: Classification
    model_version: str
    inference_latency_ms: float
    timestamp_utc: datetime


# === Endpoints ===
@app.get('/health')
def health():
    return {'status': 'ok', 'model': service.model_version, 'loaded_at': service.loaded_at.isoformat()}


@app.post('/forecast/pm25', response_model=ForecastResponse)
def forecast_pm25(req: ForecastRequest):
    t0 = time.perf_counter()
    try:
        prediction, ci_lo, ci_hi = service.predict(req.station_id, req.features.model_dump())
    except KeyError as e:
        raise HTTPException(status_code=400, detail=f'Unbekannte Station: {e}')
    except Exception as e:
        raise HTTPException(status_code=500, detail=f'Inferenz-Fehler: {e}')
    latency_ms = (time.perf_counter() - t0) * 1000

    forecast_for = req.timestamp_utc + timedelta(hours=24)
    return ForecastResponse(
        station_id=req.station_id,
        forecast_for_utc=forecast_for,
        pm25_prediction=round(prediction, 2),
        pm25_confidence_interval_95=(round(ci_lo, 2), round(ci_hi, 2)),
        classification=Classification(
            threshold_ug_m3=req.classification_threshold,
            exceedance_predicted=bool(prediction >= req.classification_threshold),
            recall_at_threshold=service.recall_at(req.classification_threshold),
        ),
        model_version=service.model_version,
        inference_latency_ms=round(latency_ms, 2),
        timestamp_utc=datetime.now(timezone.utc),
    )


@app.get('/')
def root():
    return {
        'service': 'AirSense PM2.5 Forecasting',
        'version': service.model_version,
        'endpoints': ['/health', '/forecast/pm25', '/live/stuttgart', '/docs'],
    }


# === Live-Endpoint für Frontend (proxy zu WAQI) ============================
WIND_DEG_TO_COMPASS = {
    0: 'N', 22.5: 'NNE', 45: 'NE', 67.5: 'ENE',
    90: 'E', 112.5: 'ESE', 135: 'SE', 157.5: 'SSE',
    180: 'S', 202.5: 'SSW', 225: 'SW', 247.5: 'WSW',
    270: 'W', 292.5: 'WNW', 315: 'NW', 337.5: 'NNW',
}

LIVE_DEFAULTS = {
    'PM25': 25.0, 'PM10': 35.0, 'CO': 400.0, 'NO2': 30.0, 'SO2': 5.0, 'O3': 60.0,
    'TEMP': 12.0, 'PRES': 1013.0, 'DEWP': 6.0, 'RAIN': 0.0, 'WSPM': 2.0, 'wd': 'W',
}


def _deg_to_compass(deg: Optional[float]) -> str:
    if deg is None:
        return LIVE_DEFAULTS['wd']
    deg = deg % 360
    closest = min(WIND_DEG_TO_COMPASS.keys(), key=lambda k: abs(k - deg))
    return WIND_DEG_TO_COMPASS[closest]


@app.get('/live/stuttgart')
def live_stuttgart():
    """Holt aktuelle Stuttgart-Werte von WAQI und liefert direkt einen Forecast.

    Erfordert die Umgebungsvariable WAQI_TOKEN (kostenlos via aqicn.org).
    Falls kein Token gesetzt: liefert Defaults zur UI-Demonstration.
    """
    token = os.environ.get('WAQI_TOKEN')
    raw = None
    station_name = 'Stuttgart (Default-Werte)'
    observed_at = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')

    if token:
        try:
            r = requests.get(
                'https://api.waqi.info/feed/stuttgart/',
                params={'token': token}, timeout=8,
            )
            data = r.json()
            if data.get('status') == 'ok':
                raw = data['data'].get('iaqi', {})
                station_name = data['data'].get('city', {}).get('name', 'Stuttgart')
                observed_at = data['data'].get('time', {}).get('s', observed_at)
        except Exception as e:
            raise HTTPException(status_code=502, detail=f'WAQI-API-Fehler: {e}')

    def get(k):
        if raw is None:
            return None
        v = raw.get(k, {}).get('v')
        return v if v is not None else None

    features = dict(LIVE_DEFAULTS)
    if raw is not None:
        for waqi_key, our_key in [
            ('pm25', 'PM25'), ('pm10', 'PM10'), ('co', 'CO'),
            ('no2', 'NO2'), ('so2', 'SO2'), ('o3', 'O3'),
            ('t', 'TEMP'), ('p', 'PRES'), ('dew', 'DEWP'),
            ('w', 'WSPM'),
        ]:
            v = get(waqi_key)
            if v is not None:
                features[our_key] = float(v)
        wd_deg = get('wd')
        if wd_deg is not None:
            features['wd'] = _deg_to_compass(float(wd_deg))

    # Forecast erstellen
    pred, ci_lo, ci_hi = service.predict('stuttgart_live', features)

    return {
        'station': station_name,
        'observed_at': observed_at,
        'current_pm25': features['PM25'],
        'features': features,
        'forecast': {
            'pm25_prediction': round(pred, 2),
            'pm25_confidence_interval_95': [round(ci_lo, 2), round(ci_hi, 2)],
            'classification': {
                'threshold_ug_m3': 51.1,
                'exceedance_predicted': bool(pred >= 51.1),
                'recall_at_threshold': service.recall_at(51.1),
            },
        },
        'model_version': service.model_version,
        'note': (
            'Modell auf Beijing-Daten kalibriert; Demo zeigt Pipeline-'
            'Funktionalität, keine Stuttgart-Prognosegüte.'
            if raw else
            'Kein WAQI_TOKEN gesetzt — Default-Werte verwendet.'
        ),
    }
