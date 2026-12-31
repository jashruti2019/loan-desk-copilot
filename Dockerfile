# One image with everything: the built screens are served by the FastAPI server.
# Build and start with:  docker compose up --build   then open http://localhost:8000

# Stage 1: build the screens (React + Vite)
FROM node:24-alpine AS screens
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: the API (Python), plus the built screens and the dev sample files
FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/ backend/
COPY data/dev/ data/dev/
COPY --from=screens /app/frontend/dist frontend/dist
WORKDIR /app/backend
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
