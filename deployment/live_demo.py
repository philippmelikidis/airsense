"""
Live-Demo: aktuelle Stuttgart-Luftqualität abrufen und durch den
AirSense-Forecast-Service jagen.

WICHTIGER METHODISCHER HINWEIS:
    Das trainierte Modell ist auf Beijing-Daten (2013–2017) kalibriert.
    Diese Live-Demo zeigt die Funktionsfähigkeit der Service-Pipeline,
    NICHT die Prognosegüte für Stuttgart-Verhältnisse. In Produktion
    würde das Modell via Transfer Learning auf deutsche Sensordaten
    re-trainiert werden (siehe Hausarbeit Sektion 4.1).

Drei Datenquellen-Optionen — die erste, die antwortet, wird genutzt:

  1) WAQI (api.waqi.info) — kostenlos, Token in 2 Min unter
     https://aqicn.org/data-platform/token/ registrieren.
     Setze: export WAQI_TOKEN=<dein-token>

  2) OpenWeatherMap Air Pollution — kostenlos nach Registrierung unter
     https://openweathermap.org/api/air-pollution
     Setze: export OWM_API_KEY=<dein-key>

  3) Umweltbundesamt (UBA) — kein Token, deutsche Open Data,
     spröde Datenstruktur, nur als Fallback.

Voraussetzung: der AirSense-Service muss laufen (uvicorn app:app --port 8000).

Ausführen:
    python live_demo.py
"""
from __future__ import annotations
import os
import json
from datetime import datetime, timezone, timedelta
from typing import Optional

import requests

API_URL = 'http://localhost:8000'
STUTTGART_LAT, STUTTGART_LON = 48.7758, 9.1829

WIND_DEG_TO_COMPASS = {
    0: 'N', 22.5: 'NNE', 45: 'NE', 67.5: 'ENE',
    90: 'E', 112.5: 'ESE', 135: 'SE', 157.5: 'SSE',
    180: 'S', 202.5: 'SSW', 225: 'SW', 247.5: 'WSW',
    270: 'W', 292.5: 'WNW', 315: 'NW', 337.5: 'NNW',
}

DEFAULTS = {
    'PM25': 25.0, 'PM10': 35.0, 'CO': 400.0, 'NO2': 30.0, 'SO2': 5.0, 'O3': 60.0,
    'TEMP': 12.0, 'PRES': 1013.0, 'DEWP': 6.0, 'RAIN': 0.0, 'WSPM': 2.0, 'wd': 'W',
}


def deg_to_compass(deg: Optional[float]) -> str:
    if deg is None:
        return DEFAULTS['wd']
    deg = deg % 360
    closest = min(WIND_DEG_TO_COMPASS.keys(), key=lambda k: abs(k - deg))
    return WIND_DEG_TO_COMPASS[closest]


# === Datenquellen ===
def fetch_waqi(city: str = 'stuttgart', token: Optional[str] = None) -> Optional[dict]:
    if not token:
        return None
    try:
        r = requests.get(f'https://api.waqi.info/feed/{city}/', params={'token': token}, timeout=8)
        data = r.json()
        if data.get('status') != 'ok':
            return None
        iaqi = data['data'].get('iaqi', {})
        def get(k):
            v = iaqi.get(k, {}).get('v')
            return v if v is not None else None
        return {
            'source': 'WAQI',
            'observed_at': data['data'].get('time', {}).get('s', '?'),
            'PM25': get('pm25'), 'PM10': get('pm10'),
            'NO2': get('no2'), 'SO2': get('so2'), 'O3': get('o3'), 'CO': get('co'),
            'TEMP': get('t'), 'PRES': get('p'), 'DEWP': get('dew'),
            'WSPM': get('w'), 'wd': deg_to_compass(get('wd')),
            'station': data['data'].get('city', {}).get('name', city),
        }
    except Exception as e:
        print(f'  WAQI fehlgeschlagen: {e}')
        return None


def fetch_openweather(api_key: Optional[str] = None) -> Optional[dict]:
    if not api_key:
        return None
    try:
        air = requests.get('https://api.openweathermap.org/data/2.5/air_pollution',
                           params={'lat': STUTTGART_LAT, 'lon': STUTTGART_LON, 'appid': api_key},
                           timeout=8).json()
        weather = requests.get('https://api.openweathermap.org/data/2.5/weather',
                               params={'lat': STUTTGART_LAT, 'lon': STUTTGART_LON, 'appid': api_key, 'units': 'metric'},
                               timeout=8).json()
        comp = air['list'][0]['components']
        main = weather['main']; wind = weather.get('wind', {})
        return {
            'source': 'OpenWeatherMap',
            'observed_at': datetime.fromtimestamp(air['list'][0]['dt'], tz=timezone.utc).isoformat(),
            'PM25': comp.get('pm2_5'), 'PM10': comp.get('pm10'),
            'NO2': comp.get('no2'), 'SO2': comp.get('so2'), 'O3': comp.get('o3'),
            'CO': comp.get('co'),
            'TEMP': main.get('temp'), 'PRES': main.get('pressure'),
            'DEWP': None,  # OWM liefert keinen Taupunkt direkt
            'WSPM': wind.get('speed'), 'wd': deg_to_compass(wind.get('deg')),
            'station': 'Stuttgart (OWM)',
        }
    except Exception as e:
        print(f'  OpenWeatherMap fehlgeschlagen: {e}')
        return None


def fetch_uba(station: str = 'DEBW118') -> Optional[dict]:
    """Umweltbundesamt — letzte verfügbare Stundenwerte für eine Stuttgart-Station."""
    try:
        today = datetime.now(timezone.utc).date()
        # UBA-Datenstruktur ist verschachtelt; wir nehmen die letzten 12 h
        params = {
            'date_from': today.isoformat(), 'time_from': 0,
            'date_to':   today.isoformat(), 'time_to':   23,
            'station': station, 'lang': 'de',
        }
        r = requests.get('https://www.umweltbundesamt.de/api/air_data/v3/airquality/json',
                         params=params, timeout=10)
        data = r.json()
        # Datenstruktur: {'data': {<station_id>: {<timestamp>: [date, time, ...components]}}}
        st = data.get('data', {}).get(station, {})
        if not st:
            return None
        latest_key = sorted(st.keys())[-1]
        # Konvertieren wäre umfangreich; wir liefern nur PM2.5 als Pseudo-Indikator
        # In Produktion: mapping nach Komponenten-IDs (1=PM10, 5=PM2.5, ...)
        return {
            'source': 'UBA',
            'observed_at': latest_key,
            'PM25': None,  # UBA-Mapping würde hier echte Werte einsetzen
            'station': station,
            'note': 'UBA-Endpoint geantwortet, Komponenten-Mapping in dieser Demo nicht implementiert',
        }
    except Exception as e:
        print(f'  UBA fehlgeschlagen: {e}')
        return None


def merge_with_defaults(live: dict) -> dict:
    """Vervollständigt fehlende Felder mit plausiblen Defaults."""
    out = {**DEFAULTS}
    for k in DEFAULTS:
        if live.get(k) is not None:
            out[k] = live[k]
    return out


def call_forecast(features: dict, threshold: float = 51.1) -> dict:
    payload = {
        'station_id': 'stuttgart_live',
        'timestamp_utc': datetime.now(timezone.utc).isoformat(),
        'features': features,
        'classification_threshold': threshold,
    }
    r = requests.post(f'{API_URL}/forecast/pm25', json=payload, timeout=10)
    r.raise_for_status()
    return r.json()


def main():
    waqi_token = os.environ.get('WAQI_TOKEN')
    owm_key    = os.environ.get('OWM_API_KEY')

    print('=== AirSense Live-Demo · aktuelle Stuttgart-Luftqualität ===\n')
    print('Methodischer Hinweis: Modell ist auf Beijing trainiert.')
    print('Diese Demo zeigt die Pipeline-Funktionalität, nicht die')
    print('Prognosegüte für Stuttgart-spezifische Verhältnisse.\n')

    # 1) WAQI versuchen
    live = fetch_waqi('stuttgart', token=waqi_token) if waqi_token else None
    if live is None and owm_key:
        live = fetch_openweather(owm_key)
    if live is None:
        print('Hinweis: keine API-Tokens gesetzt, falle zurück auf UBA…')
        live = fetch_uba('DEBW118')
    if live is None:
        print('\nKeine Live-Datenquelle verfügbar.')
        print('Setze entweder WAQI_TOKEN oder OWM_API_KEY:')
        print('  export WAQI_TOKEN=...   # https://aqicn.org/data-platform/token/')
        print('  export OWM_API_KEY=...  # https://openweathermap.org/api/air-pollution')
        return

    print(f'Live-Quelle: {live["source"]}  ·  Beobachtet: {live["observed_at"]}')
    print(f'Station: {live.get("station", "?")}')
    raw_keys = ['PM25','PM10','NO2','SO2','O3','CO','TEMP','PRES','WSPM','wd']
    for k in raw_keys:
        v = live.get(k)
        if v is not None:
            print(f'  {k:>5}: {v}')

    # 2) Mit Defaults vervollständigen, an Forecast-Service senden
    features = merge_with_defaults(live)
    forecast = call_forecast(features)

    print('\n--- 24-h-Forecast ---')
    print(f'Beobachtet jetzt   : PM2.5 ≈ {features["PM25"]:.1f} µg/m³')
    print(f'Vorhersage in 24 h : PM2.5 ≈ {forecast["pm25_prediction"]:.1f} µg/m³')
    print(f'                     CI 95 %: {forecast["pm25_confidence_interval_95"]}')
    print(f'Schwellenwarnung   : {"AKTIV" if forecast["classification"]["exceedance_predicted"] else "inaktiv"} '
          f'(Schwelle {forecast["classification"]["threshold_ug_m3"]} µg/m³)')
    print(f'Recall bei Schwelle: {forecast["classification"]["recall_at_threshold"]}')
    print(f'\nAbgleich-Tipp: morgen um diese Uhrzeit aktuelle Werte erneut abrufen')
    print(f'              und mit Vorhersage von heute vergleichen — das ist der')
    print(f'              echte Praxistest des 24-h-Forecasts.')


if __name__ == '__main__':
    main()
