# ML-1 pipeline image (T-29, UHM-73).
# Draft: this image has not been built or run yet.
#
# Build (repo root):
#   docker build -t uhm-ml1 .
#
# Smoke test on the sample table (no data needed; not a source of results):
#   docker run --rm uhm-ml1 python scripts/run_ml1_modelling.py --out-dir runs/smoke --fixture --fast
#
# Real run. data/ must hold the snapshot, its manifest and the dissemination area files
# (see "Data files" in README.md). Results appear in runs/docker on the host:
#   docker run --rm -v "$PWD/data:/app/data:ro" -v "$PWD/runs:/app/runs" uhm-ml1
#
# On Linux, add --user "$(id -u):$(id -g)" so the container can write to runs/.
# A real run needs about 4 GB of memory; raise Docker's memory limit if it is lower.
# The image holds no .git folder, so code_version in the run report is empty.

FROM python:3.11.13-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    MPLCONFIGDIR=/tmp/matplotlib

# OpenMP library that XGBoost needs
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Dependencies first, so a code change does not reinstall them
COPY requirements.lock.txt .
RUN pip install -r requirements.lock.txt

COPY config.yaml .
COPY src/ src/
COPY scripts/ scripts/
COPY fixtures/ fixtures/

# Run as an ordinary user; only the output folder is writable
RUN useradd --create-home app \
    && mkdir -p data runs \
    && chown app runs
USER app

CMD ["python", "scripts/run_ml1_modelling.py", "--out-dir", "runs/docker"]
