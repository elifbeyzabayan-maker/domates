# Narration humanizer service. CPU by default; for GPU synthesis point KOKOROTTS_URL at a GPU kokoroTTS container.
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY humanizer/requirements.txt /app/humanizer/requirements.txt
RUN pip install --no-cache-dir -r /app/humanizer/requirements.txt
# Local Kokoro-82M (Apache-2.0) ONNX model for the CPU fallback engine
ARG KOKORO_URL=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
RUN mkdir -p /app/.kokoro && curl -sL --retry 4 -o /app/.kokoro/kokoro-v1.0.onnx $KOKORO_URL/kokoro-v1.0.onnx \
    && curl -sL --retry 4 -o /app/.kokoro/voices-v1.0.bin $KOKORO_URL/voices-v1.0.bin
COPY humanizer /app/humanizer
ENV KOKORO_DIR=/app/.kokoro HUMANIZER_DATA=/data PYTHONUNBUFFERED=1
VOLUME /data
EXPOSE 8090
HEALTHCHECK --interval=30s --timeout=10s CMD curl -sf localhost:8090/health || exit 1
CMD ["uvicorn", "humanizer.service:app", "--host", "0.0.0.0", "--port", "8090"]
