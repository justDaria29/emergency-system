FROM python:3.10-slim

WORKDIR /app


COPY auth-service/requirements.txt /app/auth-service/

RUN apt-get update && apt-get install -y \
    build-essential \
    python3-dev \
    default-libmysqlclient-dev \
    pkg-config \
    curl \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir -r /app/auth-service/requirements.txt


COPY auth-service /app/auth-service


ENV PYTHONPATH=/app:/app/auth-service


EXPOSE 5001


CMD ["python", "/app/auth-service/app.py"]