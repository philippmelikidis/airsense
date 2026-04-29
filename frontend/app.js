/* =========================================================================
   AirSense Frontend Demo — Application Logic
   Vanilla JS, fetcht den FastAPI-Service auf localhost:8000.
   ========================================================================= */

const API_URL = 'http://localhost:8000';

// Recall-Lookup analog zu deployment/model_service.py
const THRESHOLD_RECALL = {
    35: 0.985, 40: 0.975, 45: 0.965, 50: 0.952, 51: 0.945,
    55: 0.918, 60: 0.871, 65: 0.835, 70: 0.768, 75: 0.690,
    80: 0.612, 90: 0.451, 100: 0.290, 110: 0.180, 120: 0.110,
};

function recallAt(threshold) {
    const keys = Object.keys(THRESHOLD_RECALL).map(Number).sort((a, b) => a - b);
    if (threshold <= keys[0]) return THRESHOLD_RECALL[keys[0]];
    if (threshold >= keys[keys.length - 1]) return THRESHOLD_RECALL[keys[keys.length - 1]];
    for (let i = 0; i < keys.length - 1; i++) {
        const lo = keys[i], hi = keys[i + 1];
        if (threshold >= lo && threshold <= hi) {
            const w = (threshold - lo) / (hi - lo);
            return THRESHOLD_RECALL[lo] * (1 - w) + THRESHOLD_RECALL[hi] * w;
        }
    }
    return 0.5;
}

// === Tab-Navigation ======================================================
document.querySelectorAll('.tab').forEach(tab => {
    tab.addEventListener('click', () => {
        document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
        document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
        tab.classList.add('active');
        document.getElementById('panel-' + tab.dataset.tab).classList.add('active');
        if (tab.dataset.tab === 'backtest' && !backtestLoaded) loadBacktest();
    });
});

// === API-Health-Check ====================================================
async function checkApiStatus() {
    const pill = document.getElementById('api-status');
    const text = document.getElementById('status-text');
    try {
        const res = await fetch(`${API_URL}/health`, { signal: AbortSignal.timeout(3000) });
        if (!res.ok) throw new Error('Bad status');
        const data = await res.json();
        pill.classList.add('ok');
        pill.classList.remove('error');
        text.textContent = `API online · v${data.model}`;
    } catch (e) {
        pill.classList.add('error');
        pill.classList.remove('ok');
        text.textContent = 'API offline (Service starten: cd deployment && uvicorn app:app)';
    }
}

// === Live-Tab ============================================================
let lastFeatures = null;

async function fetchLive() {
    document.getElementById('refresh-live').disabled = true;
    try {
        const res = await fetch(`${API_URL}/live/stuttgart`);
        if (!res.ok) {
            const err = await res.json().catch(() => ({}));
            throw new Error(err.detail || `HTTP ${res.status}`);
        }
        const data = await res.json();
        lastFeatures = data.features;
        updateLiveUI(data);
    } catch (e) {
        document.getElementById('live-station').textContent = `Fehler: ${e.message}`;
        document.getElementById('live-current').textContent = '—';
        document.getElementById('live-forecast').textContent = '—';
    } finally {
        document.getElementById('refresh-live').disabled = false;
    }
}

function updateLiveUI(data) {
    document.getElementById('live-current').textContent = data.current_pm25?.toFixed(1) ?? '—';
    document.getElementById('live-station').textContent = data.station + ' · ' + data.observed_at;
    document.getElementById('live-forecast').textContent = data.forecast.pm25_prediction?.toFixed(1) ?? '—';

    const ci = data.forecast.pm25_confidence_interval_95;
    document.getElementById('live-confidence').textContent =
        `CI 95 %: ${ci[0].toFixed(1)} – ${ci[1].toFixed(1)} µg/m³`;

    const cls = data.forecast.classification;
    const classEl = document.getElementById('live-classification');
    classEl.textContent = cls.exceedance_predicted ? 'AKTIV' : 'inaktiv';
    classEl.style.color = cls.exceedance_predicted ? 'var(--danger)' : 'var(--accent)';
    document.getElementById('live-threshold-value').textContent = `@ ${cls.threshold_ug_m3} µg/m³`;
    document.getElementById('live-recall').textContent = `Recall: ${cls.recall_at_threshold.toFixed(3)}`;

    // Features-Panel
    const featGrid = document.getElementById('live-features');
    const labels = {
        PM25: 'PM2.5', PM10: 'PM10', NO2: 'NO2', SO2: 'SO2', O3: 'O3', CO: 'CO',
        TEMP: 'Temperatur', PRES: 'Druck', DEWP: 'Taupunkt',
        RAIN: 'Niederschlag', WSPM: 'Windgeschw.', wd: 'Windrichtung',
    };
    const units = {
        PM25: 'µg/m³', PM10: 'µg/m³', NO2: 'µg/m³', SO2: 'µg/m³', O3: 'µg/m³', CO: 'µg/m³',
        TEMP: '°C', PRES: 'hPa', DEWP: '°C', RAIN: 'mm', WSPM: 'm/s', wd: '',
    };
    featGrid.innerHTML = '';
    for (const [key, label] of Object.entries(labels)) {
        if (!(key in data.features)) continue;
        const item = document.createElement('div');
        item.className = 'kv-item';
        const v = data.features[key];
        const valStr = typeof v === 'number' ? v.toFixed(1) : v;
        item.innerHTML = `<div class="kv-key">${label}</div><div class="kv-val">${valStr}<span class="kv-unit">${units[key]}</span></div>`;
        featGrid.appendChild(item);
    }
}

// === Threshold-Slider ====================================================
function setupThresholdSlider() {
    const slider = document.getElementById('threshold-slider');
    const display = document.getElementById('threshold-display');
    const recallEl = document.getElementById('threshold-recall');

    function update() {
        const val = parseInt(slider.value);
        display.textContent = `${val} µg/m³`;
        recallEl.textContent = `Recall ≈ ${recallAt(val).toFixed(3)}`;
        document.getElementById('live-threshold-value').textContent = `@ ${val} µg/m³`;

        // Live-Klassifikation neu berechnen, falls schon Forecast da ist
        const fcEl = document.getElementById('live-forecast');
        if (fcEl.textContent !== '—') {
            const fc = parseFloat(fcEl.textContent);
            const exceeds = fc >= val;
            const classEl = document.getElementById('live-classification');
            classEl.textContent = exceeds ? 'AKTIV' : 'inaktiv';
            classEl.style.color = exceeds ? 'var(--danger)' : 'var(--accent)';
            document.getElementById('live-recall').textContent = `Recall: ${recallAt(val).toFixed(3)}`;
        }
    }

    slider.addEventListener('input', update);
    update();

    document.querySelectorAll('.preset').forEach(btn => {
        btn.addEventListener('click', () => {
            slider.value = btn.dataset.value;
            update();
        });
    });
}

// === Backtest-Tab ========================================================
let backtestLoaded = false;
let backtestChart, residualsChart;

async function loadBacktest() {
    try {
        const res = await fetch('data/backtest_aotizhongxin.json');
        if (!res.ok) throw new Error('Backtest-Daten nicht gefunden');
        const data = await res.json();
        renderBacktest(data);
        backtestLoaded = true;
    } catch (e) {
        console.error('Backtest load error:', e);
        document.getElementById('backtest-period').textContent = 'Fehler';
    }
}

function renderBacktest(data) {
    document.getElementById('backtest-period').textContent =
        `${data.start_date} – ${data.end_date}`;
    document.getElementById('backtest-rmse').textContent = data.rmse.toFixed(2);
    document.getElementById('backtest-f1').textContent = data.f1.toFixed(3);

    const ctx1 = document.getElementById('backtest-chart').getContext('2d');
    backtestChart = new Chart(ctx1, {
        type: 'line',
        data: {
            labels: data.timestamps,
            datasets: [
                {
                    label: 'Beobachtet',
                    data: data.actual,
                    borderColor: '#1a1f2e', borderWidth: 1.5,
                    pointRadius: 0, tension: 0.1,
                },
                {
                    label: 'LightGBM 24-h-Forecast',
                    data: data.predicted,
                    borderColor: '#2563eb', borderWidth: 1.5,
                    pointRadius: 0, tension: 0.1,
                },
            ],
        },
        options: {
            responsive: true, maintainAspectRatio: false,
            interaction: { mode: 'index', intersect: false },
            plugins: {
                legend: { position: 'top' },
                tooltip: {
                    callbacks: {
                        label: c => `${c.dataset.label}: ${c.parsed.y.toFixed(1)} µg/m³`,
                    },
                },
                annotation: {},
            },
            scales: {
                y: { title: { display: true, text: 'PM2.5 [µg/m³]' }, beginAtZero: true },
                x: { type: 'time', time: { unit: 'day' } },
            },
        },
    });

    // Residuen pro Tag aggregieren
    const residPerDay = {};
    for (let i = 0; i < data.timestamps.length; i++) {
        const day = data.timestamps[i].slice(0, 10);
        const resid = Math.abs((data.predicted[i] ?? 0) - (data.actual[i] ?? 0));
        if (!residPerDay[day]) residPerDay[day] = [];
        residPerDay[day].push(resid);
    }
    const days = Object.keys(residPerDay).sort();
    const avgResid = days.map(d =>
        residPerDay[d].reduce((a, b) => a + b, 0) / residPerDay[d].length
    );

    const ctx2 = document.getElementById('residuals-chart').getContext('2d');
    residualsChart = new Chart(ctx2, {
        type: 'bar',
        data: {
            labels: days,
            datasets: [{
                label: 'Mittlerer absoluter Fehler [µg/m³]',
                data: avgResid,
                backgroundColor: avgResid.map(v =>
                    v > 100 ? '#dc2626' : v > 50 ? '#f59e0b' : '#10b981'
                ),
            }],
        },
        options: {
            responsive: true, maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                tooltip: {
                    callbacks: { label: c => `MAE: ${c.parsed.y.toFixed(1)} µg/m³` },
                },
            },
            scales: {
                y: { title: { display: true, text: 'MAE [µg/m³]' }, beginAtZero: true },
                x: { type: 'time', time: { unit: 'day' } },
            },
        },
    });
}

// === Service-Snippets ====================================================
const SERVICE_SAMPLES = {
    buerger: {
        service: 'AirSense Bürger-API',
        city: 'Stuttgart-Mitte',
        forecast_24h: {
            pm25_max_predicted: 71.6,
            severity_level: 'erhöht',
            health_warning_active: true,
        },
        recommendation: 'Empfindliche Personen sollten längere Aufenthalte im Freien meiden.',
    },
    industrie: {
        service: 'Compliance-Webhook',
        alert_id: 'asn-2026-04-29-aut-0142',
        facility_id: 'BASF-Werk1',
        predicted_pm25_peak: 92.3,
        exceedance_probability: 0.78,
        regulatory_threshold_ug_m3: 75,
        recommended_actions: [
            'Linie B um 30 % drosseln',
            'Filter-Wechsel auf täglich',
        ],
    },
    logistik: {
        service: 'Routing-Plugin',
        route_id: 'r-stuttgart-2026-04-29',
        segments: [
            { street: 'B14 Heilbronner Str.', risk_score: 0.21 },
            { street: 'A8 Dreieck Leonberg', risk_score: 0.81 },
        ],
        esg_metrics_24h: {
            driver_pm25_exposure_avg: 54.6,
            reduction_vs_naive_routing_pct: 23,
        },
    },
};

function renderServiceSnippets() {
    document.getElementById('snippet-buerger').textContent =
        JSON.stringify(SERVICE_SAMPLES.buerger, null, 2);
    document.getElementById('snippet-industrie').textContent =
        JSON.stringify(SERVICE_SAMPLES.industrie, null, 2);
    document.getElementById('snippet-logistik').textContent =
        JSON.stringify(SERVICE_SAMPLES.logistik, null, 2);
}

// === Init ================================================================
document.addEventListener('DOMContentLoaded', () => {
    checkApiStatus();
    setupThresholdSlider();
    renderServiceSnippets();
    fetchLive();
    document.getElementById('refresh-live').addEventListener('click', fetchLive);
    setInterval(checkApiStatus, 30_000);
});
