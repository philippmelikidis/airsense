"""
Drift-Monitor-Stub für den AirSense-Service.

Berechnet zwei Drift-Indikatoren je überwachter Feature:
- Population Stability Index (PSI) gegen Trainings-Verteilung
- Kolmogorov-Smirnov-Test (zweistichproben)

PSI-Schwellen (Industrie-Standard):
    < 0.10  : keine signifikante Verschiebung
    0.10–0.20 : leichte Verschiebung, beobachten
    > 0.20  : starke Verschiebung, Retraining-Trigger

Im produktiven Einsatz wird dieser Stub als Cron-Job alle 6 Stunden gegen
die letzten 7 Tage Inferenz-Daten gefahren. Bei PSI > 0.2 für ≥ 3
Schlüsselfeatures wird automatisch ein Retraining-Job in der MLflow-
gesteuerten Pipeline ausgelöst.
"""
from __future__ import annotations
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

import numpy as np

# Schlüsselfeatures, deren Drift wir besonders beobachten
KEY_FEATURES = ['PM25', 'PM10', 'CO', 'NO2', 'TEMP', 'PRES', 'WSPM']
PSI_THRESHOLD = 0.20
ALERT_FEATURES_REQUIRED = 3


def population_stability_index(reference: np.ndarray, current: np.ndarray, n_bins: int = 10) -> float:
    """Berechnet PSI zwischen Referenz- und aktueller Verteilung.

    PSI = sum( (p_curr - p_ref) * ln(p_curr / p_ref) )
    """
    edges = np.linspace(np.min(reference), np.max(reference), n_bins + 1)
    edges[-1] += 1e-9  # rechter Rand inklusiv

    ref_hist, _ = np.histogram(reference, bins=edges)
    cur_hist, _ = np.histogram(current,   bins=edges)

    # Smoothing: kein Bin darf 0 sein
    ref_p = (ref_hist + 1) / (ref_hist.sum() + n_bins)
    cur_p = (cur_hist + 1) / (cur_hist.sum() + n_bins)

    return float(np.sum((cur_p - ref_p) * np.log(cur_p / ref_p)))


def ks_statistic(reference: np.ndarray, current: np.ndarray) -> float:
    """Kolmogorov-Smirnov-Statistik (ohne SciPy-Dep)."""
    ref_sorted = np.sort(reference)
    cur_sorted = np.sort(current)
    all_vals = np.sort(np.concatenate([ref_sorted, cur_sorted]))
    cdf_ref = np.searchsorted(ref_sorted, all_vals, side='right') / len(ref_sorted)
    cdf_cur = np.searchsorted(cur_sorted, all_vals, side='right') / len(cur_sorted)
    return float(np.max(np.abs(cdf_ref - cdf_cur)))


def evaluate_drift(
    reference: dict[str, np.ndarray],
    current: dict[str, np.ndarray],
    features: Iterable[str] = KEY_FEATURES,
) -> dict:
    results = {}
    drifted_features = []
    for feat in features:
        if feat not in reference or feat not in current:
            continue
        psi = population_stability_index(reference[feat], current[feat])
        ks  = ks_statistic(reference[feat], current[feat])
        is_drifted = psi > PSI_THRESHOLD
        if is_drifted:
            drifted_features.append(feat)
        results[feat] = {
            'psi': round(psi, 4),
            'ks_stat': round(ks, 4),
            'drifted': is_drifted,
        }
    trigger_retraining = len(drifted_features) >= ALERT_FEATURES_REQUIRED
    return {
        'evaluated_at_utc': datetime.now(timezone.utc).isoformat(),
        'features': results,
        'drifted_count': len(drifted_features),
        'trigger_retraining': trigger_retraining,
        'recommendation': (
            'AUTO_RETRAIN_TRIGGERED' if trigger_retraining
            else 'MONITOR_AND_RECHECK_IN_6H'
        ),
    }


def main():
    """Demo: simuliert eine drift-positive und eine drift-negative Situation."""
    rng = np.random.default_rng(42)

    # Referenz: typische Beijing PM2.5-Verteilung
    reference = {feat: rng.lognormal(4, 1, 10_000) for feat in KEY_FEATURES}

    # Szenario 1: kein Drift
    current_ok = {feat: rng.lognormal(4, 1, 1_000) for feat in KEY_FEATURES}
    print('=== Szenario 1: kein Drift ===')
    print(json.dumps(evaluate_drift(reference, current_ok), indent=2))

    # Szenario 2: starker Drift in PM25, CO, NO2
    current_drift = {feat: rng.lognormal(4, 1, 1_000) for feat in KEY_FEATURES}
    for feat in ['PM25', 'CO', 'NO2', 'PM10']:
        current_drift[feat] = current_drift[feat] * 1.6 + 20

    print('\n=== Szenario 2: starker Drift ===')
    print(json.dumps(evaluate_drift(reference, current_drift), indent=2))


if __name__ == '__main__':
    main()
