FROM python:3.10-slim

WORKDIR /app


COPY user-service/requirements.txt /app/user-service/

RUN apt-get update && apt-get install -y \
    build-essential \
    python3-dev \
    default-libmysqlclient-dev \
    pkg-config \
    curl \
    && rm -rf /var/lib/apt/lists/*


RUN pip install --no-cache-dir -r /app/user-service/requirements.txt


COPY user-service /app/user-service


ENV PYTHONPATH=/app:/app/user-service


EXPOSE 5002


CMD ["python", "/app/user-service/app.py"]