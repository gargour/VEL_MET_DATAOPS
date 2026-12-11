FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    git \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

COPY dlt_pipeline/ ./dlt_pipeline/
COPY orchestration/ ./orchestration/
COPY dbt_transform/ ./dbt_transform/
COPY scripts/ ./scripts/
COPY contracts/ ./contracts/
COPY prefect.yaml ./prefect.yaml

CMD ["python", "orchestration/flows.py"]
