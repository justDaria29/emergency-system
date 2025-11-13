FROM python:3.10-slim

WORKDIR /app

COPY gateway/requirements.txt /app/gateway/

RUN apt-get update && apt-get install -y \
    curl \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir -r /app/gateway/requirements.txt

COPY gateway /app/gateway

ENV PYTHONPATH=/app:/app/gateway

EXPOSE 5000

CMD ["python", "/app/gateway/app.py"]