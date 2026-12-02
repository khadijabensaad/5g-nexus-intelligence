# Image unique : build React (Node 20) puis backend FastAPI (Python 3.10, comme Ubuntu 22.04)
FROM node:20-bullseye-slim AS front
WORKDIR /front
COPY frontend/package*.json ./
RUN npm install
COPY frontend/ ./
RUN npm run build

FROM python:3.10-slim
RUN apt-get update && apt-get install -y --no-install-recommends iputils-ping && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/ backend/
COPY data/ data/
COPY --from=front /front/dist frontend/dist
WORKDIR /app/backend
ENV NEXUS_DATA_DIR=/app/data NEXUS_FRONTEND_DIST=/app/frontend/dist NEXUS_DB_PATH=/app/state/nexus.db
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
