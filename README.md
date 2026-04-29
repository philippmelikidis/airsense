# AirSense Analytics — PM2.5 Forecasting Service

[![Open Notebook in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/philippmelikidis/airsense/blob/main/notebook/AirSense_PM25_Forecasting.ipynb)

Fallstudie im Modul *Artificial Intelligence* — Master Digital Business Management,
Hochschule Reutlingen, Prof. Dr. Alexander Rossmann. Deadline: 28.06.2026,
mündliche Prüfung 03.07.2026.

Eine 24-Stunden-Prognose für PM2.5-Konzentrationen auf Basis des Beijing
Multi-Site Air-Quality Datensatzes (UCI ID 501; Zhang et al. 2017),
methodisch eingebettet als Smart-City-Service der fiktiven AirSense
Analytics GmbH (Stuttgart). Die Studie kombiniert klassische Baselines
(Persistence, Climatology, ARIMA), tree-basierte ML-Modelle (Random Forest,
LightGBM) und Deep Learning (LSTM) und bewertet sie unter operativen
Gesichtspunkten eines Frühwarnsystems.

---

## Repository-Struktur

```
.
├── notebook/                     CRISP-DM Notebook (96 Cells, Phase 1–9)
│   └── AirSense_PM25_Forecasting.ipynb
├── paper/                        Hausarbeit als LaTeX + PDF
│   ├── main.tex
│   ├── references.bib
│   └── main.pdf                  (kompiliert via `latexmk -pdf`)
├── deployment/                   Lauffähiger FastAPI-Prototyp
│   ├── app.py                    REST-API mit /forecast/pm25, /health
│   ├── model_service.py          Inferenz-Klasse
│   ├── client_demo.py            Beispiel-Client mit drei Schwellenwerten
│   ├── live_demo.py              Live-Demo mit WAQI-Integration (Stuttgart)
│   ├── drift_monitor.py          PSI/KS-basierter Drift-Monitor
│   ├── Dockerfile
│   └── README.md
├── frontend/                     Browser-Demo mit Live-Charts und Service-Mockups
│   ├── index.html
│   ├── styles.css
│   ├── app.js
│   └── data/                     Vorberechnete Backtest-Outputs (JSON)
├── figures/                      Plots aus Notebook (für Hausarbeit)
├── data/                         (gitignored — lokal generiert via Notebook)
│   ├── raw/                      UCI Beijing CSVs (Auto-Download)
│   └── processed/                Train/Val/Test, Scaler, LSTM-Sequenzen
├── requirements.txt              Notebook-Dependencies
├── build_notebook.py             Generator-Skript für das Notebook (reproduzierbar)
├── README.md                     Diese Datei
├── LICENSE
└── .gitignore
```

---

## Quickstart

### Notebook ausführen

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
jupyter lab notebook/
```

Das Notebook lädt die UCI-Daten automatisch beim ersten Lauf in `data/raw/`,
führt die komplette CRISP-DM-Pipeline durch (Data Understanding →
Modeling → Evaluation) und speichert Modelle und Features unter
`data/processed/`.

### Hausarbeit (PDF) kompilieren

```bash
cd paper
latexmk -pdf main.tex
```

Erfordert TeXLive 2026+ mit `biber`. Falls XeLaTeX (echtes Arial) gewünscht:
`latexmk -xelatex main.tex`. Der Helvetica-Fallback funktioniert mit
pdfLaTeX automatisch.

### FastAPI-Service starten

```bash
cd deployment
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --port 8000 --reload
```

OpenAPI-Doku unter `http://localhost:8000/docs`. Demo-Aufrufe:

```bash
python client_demo.py    # drei Schwellenwert-Szenarien
python live_demo.py      # Live-Stuttgart-Daten (WAQI-Token nötig)
python drift_monitor.py  # PSI/KS-Drift-Diagnose
```

### Frontend-Demo öffnen

Mit dem FastAPI-Service auf Port 8000 laufend:

```bash
cd frontend
python -m http.server 3000
# dann http://localhost:3000 im Browser öffnen
```

Die Frontend-Demo zeigt einen interaktiven Backtest auf der Wintersmog-Periode
plus eine Live-Stuttgart-Komponente und Service-Bündel-Mockups.

---

## Wesentliche Ergebnisse

| Modell             | RMSE  | F1@75 | Δ vs. Persistence |
|--------------------|------:|------:|------------------:|
| Persistence        | 95,74 | 0,57  | 0 %               |
| Climatology        | 88,14 | 0,58  | +7,9 %            |
| Random Forest      | 80,86 | 0,63  | +15,5 %           |
| LSTM               | 83,06 | 0,56  | +13,3 %           |
| **LightGBM**       | **79,23** | **0,64** | **+17,2 %** |

Mit service-konfigurierter Schwelle bei 51,1 µg/m³ erreicht LightGBM einen
**F2-Score von 0,79** und einen **Recall von 0,952**, was im
Frühwarn-Service-Kontext (asymmetrische Fehlerkosten) das relevante
Performance-Kriterium ist.

Vollständige Methodik, Diskussion und Limitationen siehe `paper/main.pdf`.

---

## Datenquellen

- **Beijing Multi-Site Air-Quality** (UCI ID 501) — Zhang, S., Guo, B.,
  Dong, A., He, J., Xu, Z., & Chen, S. X. (2017). *Cautionary Tales on
  Air-Quality Improvement in Beijing*. Proc. R. Soc. A, 473(2205).
- **WAQI** (für Live-Demo) — World Air Quality Index Project,
  [aqicn.org](https://aqicn.org).

---

## License

MIT License — siehe `LICENSE`. Educational use only. Daten unter den jeweiligen
Originallizenzen (UCI: CC BY 4.0; WAQI: nicht-kommerziell).
