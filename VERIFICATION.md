# Verifikations-Checkliste vor Abgabe

Stand: 28. Juni 2026, vor finaler Abgabe und mündlicher Prüfung am 03.07.2026.

## 1. Notebook End-to-End-Lauf in frischer Umgebung

```bash
# Frischer Klon (ohne data/, ohne .venv)
git clone https://github.com/philippmelikidis/airsense.git /tmp/airsense-verify
cd /tmp/airsense-verify

# Frische venv
python3 -m venv .venv
source .venv/bin/activate
pip install --no-cache-dir -r requirements.txt

# Notebook von oben durchlaufen
jupyter lab notebook/
# → Kernel → Restart Kernel and Run All Cells
```

**Erwartung**: alle 98 Cells laufen ohne Fehler durch. Erwartete Laufzeit
auf typischem Laptop ca. 25–35 Minuten (Random Forest ≈ 5 min, LightGBM ≈ 2 min,
LSTM ≈ 12 min auf CPU). Am Ende muss in `data/processed/` liegen:
`train.pkl`, `val.pkl`, `test.pkl`, `lstm_sequences.npz`,
`scaler.joblib`, `feature_list.json`, plus ein `backtest_aotizhongxin.json`
unter `frontend/data/`.

## 2. Abgleich Notebook-Outputs vs. Hausarbeit

| Wert in Hausarbeit                    | Notebook-Quelle (Cell-Ausgabe)                    |
|---------------------------------------|---------------------------------------------------|
| 420.768 Beobachtungen                 | Phase 2 — `df_raw.shape`                          |
| ADF-Statistik –19,5                   | Phase 2 — adfuller-Output                         |
| Persistence RMSE 95,74                | Phase 4 — Persistence-Ergebnis                    |
| Climatology RMSE 88,14                | Phase 4 — Climatology-Ergebnis                    |
| ARIMA RMSE 42,21 (Demo)               | Phase 4 — ARIMA-Ergebnis                          |
| LightGBM RMSE 79,23 / F1 0,64         | Phase 5 — LightGBM-Ergebnis                       |
| Random Forest RMSE 80,86              | Phase 5 — RF-Ergebnis                             |
| LSTM RMSE 83,06                       | Phase 5 — LSTM-Ergebnis                           |
| F2-optimal Schwelle 51,1 / F2 0,79    | Phase 6.4 — Threshold-Tuning                      |
| Recall 0,952 bei Schwelle 51,1        | Phase 6.4 — Threshold-Tuning                      |
| Top-Feature `city_PM25_mean_lag1` 16,2 % | Phase 6.1 — Feature Importance                  |
| Wintermonate MAE 93,3 (Dez)           | Phase 6.3 — Residualanalyse                       |

Alle Zahlen müssen bis auf gerundete Stellen identisch sein.
Bei Abweichungen: Hausarbeit aktualisieren oder Notebook-Reproduzierbarkeit
prüfen (Random-Seed, Subsample-Frac, Hyperparameter).

## 3. PDF kompilieren und prüfen

```bash
cd paper
latexmk -C
latexmk -pdf main.tex
```

Visuelle Prüfung:
- [ ] Titel- und Inhaltsverzeichnis-Seite korrekt
- [ ] Alle 9 Pflichtpunkte als nummerierte Sektionen (1–9 + Fazit + Lit)
- [ ] EDA-Plots in Sektion 4 eingebunden
- [ ] Modellvergleichstabelle in Sektion 5
- [ ] Residualanalyse-Plot in Sektion 6.1
- [ ] Threshold-Tuning-Plot in Sektion 6.2
- [ ] Top-10-Feature-Tabelle in Sektion 6.3
- [ ] Wintersmog-Forecast-Plot in Sektion 6.4
- [ ] Architekturdiagramm in Sektion 7
- [ ] JSON-Listing in Sektion 7
- [ ] ROI-Tabelle in Sektion 9
- [ ] Literaturverzeichnis vollständig (mind. 18 Quellen)
- [ ] Seitenanzahl Text **≤ 15** (exklusive Cover, TOC, Lit)
- [ ] Keine `[TODO]`-Marker mehr im PDF

## 4. Demo-Komponenten prüfen

### FastAPI-Service
```bash
cd deployment
python3 -m venv .venv && source .venv/bin/activate
pip install --no-cache-dir -r requirements.txt
uvicorn app:app --port 8000
```
- [ ] `curl http://localhost:8000/health` liefert `{"status": "ok", ...}`
- [ ] `python client_demo.py` zeigt drei Schwellenwert-Antworten
- [ ] `python live_demo.py` (mit `WAQI_TOKEN`) zeigt aktuelle Stuttgart-Werte

### Frontend
```bash
cd frontend
python3 -m http.server 3000
# Browser: http://localhost:3000
```
- [ ] Alle vier Tabs funktionieren (Live, Backtest, Services, Architektur)
- [ ] Live-Tab zeigt API-Status "online" und aktuelle Werte
- [ ] Threshold-Slider aktualisiert Recall live
- [ ] Backtest-Tab zeigt Wintersmog-Chart und Residualen
- [ ] Service-Tab zeigt drei JSON-Snippets
- [ ] Architektur-Tab zeigt Diagramm + Modellvergleichstabelle

### Drift-Monitor
```bash
cd deployment
python drift_monitor.py
```
- [ ] Szenario 1 (kein Drift) → `MONITOR_AND_RECHECK_IN_6H`
- [ ] Szenario 2 (Drift) → `AUTO_RETRAIN_TRIGGERED`

## 5. Abgabe-Bundle

```
airsense-melikidis-2026.zip
├── notebook/
│   └── AirSense_PM25_Forecasting.ipynb
├── paper/
│   ├── main.tex
│   ├── references.bib
│   ├── main.pdf
│   └── .latexmkrc
├── deployment/
│   ├── *.py, Dockerfile, requirements.txt, README.md
├── frontend/
│   ├── index.html, styles.css, app.js
│   └── data/backtest_aotizhongxin.json
├── figures/
│   └── *.png (alle Plots aus dem Notebook)
├── README.md
├── LICENSE
└── requirements.txt
```

Aus der Aufgabe: "Abgabe der finalen Hausarbeit, Code und Daten bis 28.06.2026".
Daten = UCI-CSVs sind via Notebook auto-downloadable, daher nicht zwingend
ins Bundle. Falls im Bundle gewünscht, manuell in `data/raw/` kopieren.

## 6. Mock-Verteidigungsfragen für die mündliche Prüfung

### Methodische Fragen
- **"Warum CRISP-DM und nicht eine andere Methodik?"** → unternehmensorientiert,
  in der Praxis am verbreitetsten, deckt alle 9 Pflichtpunkte ab.
- **"Warum PM2.5 als Zielvariable, nicht PM10?"** → Tiefenwirkung in Alveolen,
  WHO-/EU-Regulierung, methodisch sauberer (keine grobe Fraktion).
- **"Warum Beijing-Daten und nicht deutsche?"** → POC mit etabliertem
  akademischem Benchmark, gepaarte Wetterdaten, Methodik via Transfer
  Learning auf eigene Sensorik übertragbar.
- **"Warum schlägt das Modell die 25-%-Hürde nicht?"** → Concept Drift
  zwischen Train/Test, Wintersmog-Outliers, 24-h-Horizont strukturell hart;
  service-konfigurierte Schwelle (F2 = 0,79, Recall 0,95) erfüllt das
  Frühwarn-Erfolgskriterium operativ.

### Modell-Fragen
- **"Warum LightGBM und nicht XGBoost?"** → kategoriale Features nativ,
  Memory-effizienter, in Air-Quality-Literatur leicht überlegen.
- **"Warum LSTM nicht besser als LightGBM?"** → Lag-Features fangen die
  Sequenzinformation für Tree-Modelle bereits ab; LSTM ohne synoptische
  Daten kein Mehrwert.
- **"Wie würdest du das Modell verbessern?"** → Synoptik-Daten, kürzerer
  Horizont, asymmetrischer Loss, Quantile-Regression für Spitzen.

### Deployment-Fragen
- **"Wie ist die Inferenz-Latenz so niedrig?"** → schlankes LightGBM
  (~8 MB), Lag-Features im Feature Store vorberechnet, kein Kontext-Aufbau
  pro Request.
- **"Was passiert bei Concept Drift?"** → PSI/KS-Monitoring, Auto-Retrain
  bei PSI > 0,2 für ≥ 3 Schlüsselfeatures.
- **"Warum FastAPI?"** → asynchron, OpenAPI-Doku auto-generiert, Pydantic
  validiert Schema, in der ML-Service-Praxis Standard.

### Service-/Effekte-Fragen
- **"Warum drei Service-Bündel statt einer einheitlichen API?"** →
  unterschiedliche Schwellen, Latenz-Anforderungen, Autorisierungs-Modelle
  je Kundengruppe; Premium-Pricing-Differenzierung.
- **"Was wenn Stuttgart-Sensorik weniger PM2.5-Variabilität hat?"** →
  Modell wird auf eigene Daten retrainiert (Transfer Learning); Service-
  Architektur bleibt unverändert.
