# GreenPulse одним контейнером: собранный интерфейс + FastAPI на одном порту ($PORT, по умолчанию 8000).
# Сборка:  docker build -t greenpulse .
# Запуск:  docker run -p 8000:8000 greenpulse   →  http://localhost:8000
# Без нейросети (меньше образ и память):  docker build --build-arg WITH_NN=0 -t greenpulse .

FROM node:22-slim AS web
WORKDIR /app/frontend
COPY frontend/ ./
RUN npm ci && npm run build

FROM python:3.12-slim
ARG WITH_NN=1
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 ECODISPATCH_DB=/app/greenpulse-public.sqlite3
WORKDIR /app
COPY requirements-lock.txt ./
RUN pip install --no-cache-dir -r requirements-lock.txt \
 && if [ "$WITH_NN" = "1" ]; then pip install --no-cache-dir torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu; fi
COPY backend ./backend
COPY data ./data
COPY docs ./docs
COPY BUILD_INFO.json ./
COPY --from=web /app/frontend/dist ./frontend/dist
# Hugging Face Spaces запускает контейнер не от root: базе SQLite нужен доступ на запись в /app
RUN useradd -m -u 1000 user && chown -R user /app
USER user
EXPOSE 8000
CMD ["sh", "-c", "uvicorn backend.team_api:create_team_app --factory --host 0.0.0.0 --port ${PORT:-8000}"]
