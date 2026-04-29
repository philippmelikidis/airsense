"""
Demo-Client für die AirSense PM2.5-Forecasting-API.

Voraussetzung: der Service läuft auf http://localhost:8000.
    cd deployment && uvicorn app:app --port 8000

Ausführen:
    python client_demo.py
"""
from __future__ import annotations
import json
import time
from datetime import datetime, timezone

import requests

API_URL = 'http://localhost:8000'


def health_check():
    r = requests.get(f'{API_URL}/health', timeout=5)
    r.raise_for_status()
    print('HEALTH:', r.json())


def forecast(payload: dict, threshold: float = 51.1):
    payload = {**payload, 'classification_threshold': threshold}
    t0 = time.perf_counter()
    r = requests.post(f'{API_URL}/forecast/pm25', json=payload, timeout=10)
    elapsed_ms = (time.perf_counter() - t0) * 1000
    r.raise_for_status()
    data = r.json()
    print(f'\nFORECAST [Schwelle {threshold} µg/m³] (Round-Trip: {elapsed_ms:.0f} ms):')
    print(json.dumps(data, indent=2, ensure_ascii=False))
    return data


def main():
    # Beispiel-Anfrage: Aotizhongxin im Wintersmog-Szenario
    request = {
        'station_id': 'aotizhongxin',
        'timestamp_utc': datetime.now(timezone.utc).isoformat(),
        'features': {
            'PM25': 62.4,
            'PM10': 78.1,
            'CO': 920.5,
            'NO2': 38.2,
            'SO2': 4.1,
            'O3': 18.7,
            'TEMP': 5.3,
            'PRES': 1023.8,
            'DEWP': -2.1,
            'RAIN': 0.0,
            'WSPM': 1.4,
            'wd': 'SE',
        },
    }

    health_check()

    print('\n=== Drei Schwellenwerte zur Service-Demo ===')
    forecast(request, threshold=75.0)   # WHO Stufe 3 (regulatorisch)
    forecast(request, threshold=51.1)   # F2-optimal aus Modell-Evaluation
    forecast(request, threshold=35.0)   # WHO Tagesgrenzwert (sehr konservativ)


if __name__ == '__main__':
    main()
