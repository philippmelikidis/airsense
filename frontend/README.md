# AirSense Frontend Demo

Browser-basierte Demo des AirSense PM2.5 Forecasting Service. Vanilla
HTML + CSS + JavaScript, keine Build-Toolchain nötig.

## Quickstart

Voraussetzung: der FastAPI-Service muss auf Port 8000 laufen.

```bash
# Terminal 1 — Backend starten
cd ../deployment
source .venv/bin/activate
export WAQI_TOKEN="dein-token"   # https://aqicn.org/data-platform/token/
uvicorn app:app --port 8000

# Terminal 2 — Frontend servieren
cd frontend
python3 -m http.server 3000
# Browser: http://localhost:3000
```

## Was die Demo zeigt

**Tab "Live · Stuttgart"** — fragt aktuelle Werte von WAQI Stuttgart über
unseren Backend-Endpoint `/live/stuttgart` ab und schickt sie durch den
Forecast-Service. Threshold-Slider erlaubt operative Schwellenkonfiguration
in Echtzeit; Recall wird live aus der Lookup-Tabelle (Phase 6.4) interpoliert.

**Tab "Backtest · Wintersmog"** — visualisiert die echten Modellvorhersagen
auf der Wintersmog-Periode Dezember 2016 – Mitte Januar 2017 an der
Aotizhongxin-Station. Zwei Charts: Forecast vs. tatsächlicher PM2.5
über die Zeit, plus mittlerer absoluter Tagesresidualwert
(Spitzen markieren die Extremereignisse, an denen das Modell
strukturell scheitert). Daten werden aus
`data/backtest_aotizhongxin.json` geladen, das im Notebook
(Phase 8.2) aus den echten Test-Daten exportiert wird.

**Tab "Service-Bündel"** — drei Karten mit JSON-Beispiel-Outputs für
Bürger-API, Industrie-Compliance-Webhook und Logistik-Routing-Plugin.

**Tab "Architektur"** — zeigt das Architekturdiagramm aus der Hausarbeit
(Sektion 7) plus die finale Modellvergleichstabelle und den verwendeten
Tech-Stack.

## Dependencies (alles via CDN, kein npm)

- Chart.js 4 + chartjs-adapter-date-fns für die Backtest- und Residuen-Charts
- Vanilla CSS für das Layout (CSS Grid + Flexbox)

## Backtest-Daten neu generieren

Die Datei `data/backtest_aotizhongxin.json` wird im Notebook erzeugt
(Phase 8.2) — siehe Notebook-Cell, die `frontend_data` exportiert.
Beim ersten Ausführen des Notebooks wird die Datei automatisch erzeugt
oder überschrieben.
