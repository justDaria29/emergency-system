FROM python:3.10-slim

WORKDIR /app


COPY device-service/requirements.txt /app/device-service/


RUN apt-get update && apt-get install -y \
    build-essential \
    python3-dev \
    default-libmysqlclient-dev \
    pkg-config \
    curl \
    && rm -rf /var/lib/apt/lists/*


RUN pip install --no-cache-dir -r /app/device-service/requirements.txt


COPY device-service /app/device-service


ENV PYTHONPATH=/app:/app/device-service


EXPOSE 5003


CMD ["python", "/app/device-service/app.py"]