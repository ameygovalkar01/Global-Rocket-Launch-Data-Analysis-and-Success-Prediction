FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend ./backend
COPY frontend ./frontend
COPY data/launches_clean.csv ./data/launches_clean.csv
COPY data/raw/org_groups.csv ./data/raw/org_groups.csv
COPY data/snapshots ./data/snapshots
COPY scripts ./scripts

RUN python -m backend.ml.train

EXPOSE 8000

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
