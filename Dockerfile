FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg curl \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY scripts/ scripts/
RUN bash scripts/download_voices.sh /app/voices

# Run as a normal user, not root: a bug in a library then can't take over the container.
# uid 1000 = the usual first user on a Linux VPS, so ./secrets stays writable.
RUN useradd --create-home --uid 1000 app \
    && mkdir -p /home/app/.cache/huggingface && chown -R app:app /home/app
COPY --chown=app:app . .
USER app
ENV VOICES_DIR=/app/voices PYTHONUNBUFFERED=1 HF_HOME=/home/app/.cache/huggingface
