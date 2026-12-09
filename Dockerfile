FROM python:3.13-slim AS build
WORKDIR /build
COPY requirements.txt requirements-lock.txt ./
RUN python -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt -c requirements-lock.txt

FROM python:3.13-slim
ENV PATH="/opt/venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 ANONYMIZED_TELEMETRY=False
WORKDIR /app
COPY --from=build /opt/venv /opt/venv
COPY --chown=10001:10001 . .
RUN useradd --uid 10001 --create-home appuser && test -s chroma_index/manifest.json && test -s data/embedding_model/onnx/model.onnx
USER 10001
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn src.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
