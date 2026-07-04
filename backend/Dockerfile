FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md /app/
COPY backend /app/backend
COPY scripts /app/scripts
RUN pip install --no-cache-dir -e /app
ENV PYTHONPATH=/app/backend
WORKDIR /app
