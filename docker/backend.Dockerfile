# PN Studio AI backend images (Linux). Build from the project root:
#   docker build -f docker/backend.Dockerfile --target api    -t pn-api .
#   docker build -f docker/backend.Dockerfile --target worker -t pn-worker .
# Free/open-source only: Debian, FFmpeg, Noto fonts, Python packages, WanGP.

# ---------- base: Python + FFmpeg + fonts + our backend ----------
FROM python:3.11-slim-trixie AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PN_ENV=prod
# ffmpeg 7.x (drawtext + HarfBuzz → correct Hindi), Noto fonts (Latin + Devanagari), tini (clean signals)
RUN apt-get update && apt-get install -y --no-install-recommends \
        ffmpeg fonts-noto-core fonts-dejavu-core tini ca-certificates \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
# deps first (better layer cache), then the code
COPY backend/pyproject.toml backend/pyproject.toml
COPY backend/pn_studio/__init__.py backend/pn_studio/__init__.py
RUN pip install -e ./backend
COPY backend/pn_studio backend/pn_studio
COPY config config
COPY assets assets
# runs as a normal user; data/ is a volume
RUN useradd --create-home --uid 1000 pn && mkdir -p data && chown -R pn:pn /app
USER pn
ENTRYPOINT ["/usr/bin/tini", "--"]

# ---------- api: FastAPI behind nginx ----------
FROM base AS api
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=4)"
# --proxy-headers: trust X-Forwarded-For from nginx so rate limits stay per user (API port is not published)
CMD ["uvicorn", "pn_studio.main:app", "--host", "0.0.0.0", "--port", "8000", \
     "--proxy-headers", "--forwarded-allow-ips", "*", "--workers", "1"]

# ---------- worker: + WanGP (own venv, PyTorch CUDA 13) ----------
FROM base AS worker
USER root
RUN apt-get update && apt-get install -y --no-install-recommends git build-essential libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*
# Pinned WanGP version (the one tested on the RTX 3050). Update on purpose, then re-test.
ARG WANGP_COMMIT=431c830f358e80944b150e011eef00b669f35d02
RUN git clone https://github.com/deepbeepmeep/Wan2GP.git engine/Wan2GP \
    && git -C engine/Wan2GP checkout "$WANGP_COMMIT" \
    && python -m venv engine/Wan2GP/venv \
    && engine/Wan2GP/venv/bin/pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu130 \
    && engine/Wan2GP/venv/bin/pip install -r engine/Wan2GP/requirements.txt truststore \
    && chown -R pn:pn engine
USER pn
# model weights (~14 GB) live in a volume: engine/Wan2GP/ckpts
CMD ["python", "-m", "pn_studio.worker"]
