# Backend image: FastAPI + Uvicorn
FROM python:3.11-slim

# PyMuPDF wheels are self-contained; keep the image lean.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY app ./app

EXPOSE 8000

# Bind to 0.0.0.0 so the container is reachable from the host / compose network.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
