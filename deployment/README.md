# AirSense PM2.5 Forecasting Service — Deployment

Lauffähiger Prototyp des Modell-Service auf Basis FastAPI + LightGBM.
Begleitet die Hausarbeit-Sektionen 6 (Deployment) und 7 (Datenbasierte Services).

## Quickstart

```bash
# 1) Dependencies installieren
pip install -r requirements.txt

# 2) Service starten
uvicorn app:app --port 8000 --reload

# 3) In zweitem Terminal: Demo-Client laufen lassen
python client_demo.py
```

Alternativ als Docker-Container:

```bash
docker build -t airsense:1.3.0 .
docker run -p 8000:8000 airsense:1.3.0
```

OpenAPI-Doku live unter http://localhost:8000/docs.

## Komponenten

| Datei | Zweck |
|---|---|
| `app.py` | FastAPI-Application mit `/forecast/pm25`, `/health`, `/` |
| `model_service.py` | Inferenz-Klasse + Schwellenwert-Recall-Lookup |
| `client_demo.py` | Beispiel-Client mit drei Schwellenwert-Szenarien |
| `drift_monitor.py` | Population-Stability-Index- und KS-basiertes Drift-Monitoring |
| `Dockerfile` | Container-Image-Definition |
| `requirements.txt` | Pinning der Python-Dependencies |

## Architektur-Mapping

Dieses Bundle implementiert die mittlere und rechte Schicht des Architektur-
Diagramms aus Notebook-Sektion 6.1 prototypisch. Die linke Schicht
(Sensorströme + Wetter-API + Object Storage + Feature Store) wird in
Produktion durch Cloud-Dienste realisiert (z. B. AWS Kinesis →
S3 → Feast). Für den Prototyp delegiert `model_service.predict()` an eine
heuristische Stub-Vorhersage, die die mathematische Form einer realen
Inferenz nachbildet, ohne Lag-Kontext aus einem Feature Store zu benötigen.

## API-Beispiel

```bash
curl -X POST http://localhost:8000/forecast/pm25 \
     -H "Content-Type: application/json" \
     -d '{
        "station_id": "aotizhongxin",
        "timestamp_utc": "2026-04-29T08:00:00Z",
        "features": {
            "PM25": 62.4, "PM10": 78.1, "CO": 920.5, "NO2": 38.2,
            "SO2": 4.1, "O3": 18.7, "TEMP": 5.3, "PRES": 1023.8,
            "DEWP": -2.1, "RAIN": 0.0, "WSPM": 1.4, "wd": "SE"
        },
        "classification_threshold": 51.1
     }'
```

Antwort:

```json
{
  "station_id": "aotizhongxin",
  "forecast_for_utc": "2026-04-30T08:00:00Z",
  "pm25_prediction": 71.6,
  "pm25_confidence_interval_95": [54.2, 89.0],
  "classification": {
    "threshold_ug_m3": 51.1,
    "exceedance_predicted": true,
    "recall_at_threshold": 0.952
  },
  "model_version": "1.3.0",
  "inference_latency_ms": 18,
  "timestamp_utc": "2026-04-29T08:00:00.123456+00:00"
}
```

## Live-Demo (aktuelle Stuttgart-Luftqualität)

Für die mündliche Prüfung besonders wirksam: aktuelle Live-Daten aus
Stuttgart durch unseren Forecast-Service jagen und dann morgen prüfen,
wie nahe die Vorhersage an der Realität war.

```bash
# Token kostenlos registrieren (2 Minuten):
#   https://aqicn.org/data-platform/token/
export WAQI_TOKEN="<dein-token>"

# In einem Terminal: Service laufen lassen
uvicorn app:app --port 8000

# In anderem Terminal: Live-Demo
python live_demo.py
```

Alternative API: `OWM_API_KEY` aus
[openweathermap.org/api/air-pollution](https://openweathermap.org/api/air-pollution).

**Methodischer Hinweis**: das Modell ist auf Beijing-Daten kalibriert.
Die Live-Demo zeigt die Pipeline-Funktionalität, nicht die Prognosegüte
für Stuttgart-spezifische Verhältnisse — das wäre Aufgabe einer
Transfer-Learning-Phase mit deutschen Trainingsdaten (siehe Hausarbeit
Sektion 4.1).

## Drift-Monitor

`drift_monitor.py` simuliert zwei Szenarien (kein Drift / starker Drift) und
zeigt das Trigger-Verhalten. In Produktion läuft dieser Monitor als
Cron-Job alle sechs Stunden gegen die letzten sieben Tage Inferenz-Daten;
bei `trigger_retraining: true` wird über die MLflow-Pipeline ein
automatisches Retraining angestoßen.

Standalone testen:

```bash
python drift_monitor.py
```
