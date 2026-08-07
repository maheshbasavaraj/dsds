FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt setup.py README.md ./
COPY dsds ./dsds

RUN pip install --no-cache-dir -r requirements.txt \
    && pip install --no-cache-dir -e .

ENV PORT=8000
EXPOSE 8000

# shell form so $PORT expands on Railway/Render/Fly
CMD uvicorn dsds.web.app:app --host 0.0.0.0 --port ${PORT:-8000}
