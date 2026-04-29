# AirSense PM2.5 Forecasting Service — Container Image
FROM python:3.11-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# System-Dependencies (für lightgbm)
RUN apt-get update && apt-get install -y --no-install-recommends \
        libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Python-Dependencies
COPY requirements.txt ./
RUN pip install -r requirements.txt

# Application Code
COPY app.py model_service.py drift_monitor.py ./

# Modell-Artefakte (in Produktion via Volume-Mount oder S3-Sync)
# COPY ../data/processed/lgb_model.pkl ../data/processed/feature_list.json /app/data/

EXPOSE 8000

# Health Check für Container-Orchestrierung
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request,sys; \
                 sys.exit(0 if urllib.request.urlopen('http://localhost:8000/health').status == 200 else 1)"

# Start des FastAPI-Servers über uvicorn
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
