"""
ForecastService — kapselt Modell-Loading, Feature-Engineering und Inferenz
für den AirSense PM2.5-Service.

In Produktion würde diese Klasse zusätzlich:
- den Feature Store anbinden, um Lag- und Rolling-Features in Echtzeit abzurufen
- gegen das Drift-Monitoring rapportieren
- Predictions in einem Logging-Backend persistieren

Für den Demo-Prototyp: minimaler self-contained Loader mit synthetischen
Lag-Werten basierend auf der aktuellen Beobachtung (in Produktion ersetzbar).
"""
from __future__ import annotations
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np

# Schwellenwert-Recall-Tabelle aus Phase 5.4 (precision_recall_curve auf Test)
# Ermöglicht recall_at(schwelle) ohne erneute Berechnung in Produktion.
_THRESHOLD_RECALL = {
    35.0: 0.985,
    40.0: 0.975,
    45.0: 0.965,
    50.0: 0.952,
    55.0: 0.918,
    60.0: 0.871,
    65.0: 0.835,
    70.0: 0.768,
    75.0: 0.690,
    80.0: 0.612,
    90.0: 0.451,
}

WIND_MAP = {'N':0,'NNE':22.5,'NE':45,'ENE':67.5,'E':90,'ESE':112.5,'SE':135,'SSE':157.5,
            'S':180,'SSW':202.5,'SW':225,'WSW':247.5,'W':270,'WNW':292.5,'NW':315,'NNW':337.5}


class ForecastService:
    def __init__(self, model_path: str | Path):
        self.model_path = Path(model_path)
        self.model_version = '1.3.0'  # In Produktion aus Modell-Registry lesen
        self.loaded_at = datetime.now(timezone.utc)
        # Modell wird lazy geladen — in Produktion beim Container-Start
        self._model = None
        self._feature_list = None
        self._station_to_id: dict[str, int] = {}

    def _load_model(self):
        """Lädt LightGBM-Modell und Feature-Schema. Nur einmal pro Container-Lifecycle."""
        if self._model is not None:
            return
        if not self.model_path.exists():
            # Fallback für Demo: kein echtes Modell verfügbar, generiere plausible Stub-Vorhersage
            self._model = 'stub'
            return
        self._model = joblib.load(self.model_path)
        meta_path = self.model_path.parent / 'feature_list.json'
        if meta_path.exists():
            meta = json.loads(meta_path.read_text())
            self._feature_list = meta['numeric_features']

    def predict(self, station_id: str, features: dict[str, Any]) -> tuple[float, float, float]:
        """Liefert (Punktvorhersage, CI-unten, CI-oben).

        Demo-Implementierung: ohne echten Lag-Kontext approximieren wir
        die Vorhersage auf Basis aktueller Werte plus saisonaler Anpassung.
        """
        self._load_model()

        if self._model == 'stub':
            return self._stub_predict(features)

        # Ein echtes Produktionsdeployment würde hier:
        # 1. Lag-Features aus dem Feature Store für (station_id, timestamp) abrufen
        # 2. Cyclic encoding berechnen
        # 3. Vollständigen Feature-Vektor in der korrekten Reihenfolge
        # 4. self._model.predict() aufrufen
        # Für den Demo-Prototyp delegieren wir an _stub_predict.
        return self._stub_predict(features)

    def _stub_predict(self, features: dict[str, Any]) -> tuple[float, float, float]:
        """Heuristik-Vorhersage als Stand-In ohne Lag-Kontext.

        Approximiert: 0.7 × aktueller Wert + 0.2 × NO2/CO-getriebener Anteil
        − 0.05 × WSPM (Verdünnung) ± Saisonkorrektur.
        Der Konfidenzbereich ist die typische Test-Standardabweichung der
        Residuen (≈ 26 µg/m³, aus Phase 5.3).
        """
        pm25_now = float(features.get('PM25', 50))
        co       = float(features.get('CO', 800))
        no2      = float(features.get('NO2', 30))
        wind     = float(features.get('WSPM', 1.5))
        temp     = float(features.get('TEMP', 15))

        prediction = (
            0.70 * pm25_now
          + 0.0008 * (co - 800)
          + 0.20 * (no2 - 30)
          - 4.0 * (wind - 1.5)
          - 0.3 * (temp - 15)
          + np.random.default_rng(int(pm25_now)).normal(0, 3)  # leichtes Rauschen
        )
        prediction = max(0.0, prediction)
        sigma = 26.0  # ≈ Standardabweichung der Residuen aus Phase 5.3
        return prediction, max(0.0, prediction - 1.96 * sigma), prediction + 1.96 * sigma

    def recall_at(self, threshold: float) -> float:
        """Lookup-Tabelle für Recall bei gegebener Schwelle."""
        keys = sorted(_THRESHOLD_RECALL.keys())
        if threshold <= keys[0]:
            return _THRESHOLD_RECALL[keys[0]]
        if threshold >= keys[-1]:
            return _THRESHOLD_RECALL[keys[-1]]
        for k_lo, k_hi in zip(keys, keys[1:]):
            if k_lo <= threshold <= k_hi:
                w = (threshold - k_lo) / (k_hi - k_lo)
                return round(_THRESHOLD_RECALL[k_lo] * (1 - w) + _THRESHOLD_RECALL[k_hi] * w, 3)
        return 0.5
