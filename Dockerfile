FROM node:22-bookworm-slim AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 DATA_DIR=/app/data
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt backend/requirements-ocr.txt backend/requirements-lock.txt /app/backend/
RUN pip install --no-cache-dir -r backend/requirements.txt -r backend/requirements-ocr.txt && pip check
COPY backend/ /app/backend/
COPY --from=web /web/dist /app/frontend/dist
RUN mkdir -p /app/data /usr/local/lib/python3.12/site-packages/rapid_latex_ocr/models && useradd --uid 10001 --create-home coach && chown -R coach:coach /app /usr/local/lib/python3.12/site-packages/rapidocr/models /usr/local/lib/python3.12/site-packages/rapid_latex_ocr
USER coach
WORKDIR /app/backend
EXPOSE 8765
CMD ["python","-m","uvicorn","coach.main:app","--host","0.0.0.0","--port","8765"]
