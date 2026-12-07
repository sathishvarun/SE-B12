FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY web ./web
COPY tools/make_sample.py ./tools/make_sample.py
RUN useradd -m kural && mkdir -p /app/data && chown -R kural /app
USER kural
EXPOSE 8000
CMD ["sh", "-c", "[ -f data/sample_petitions_week49.csv ] || python tools/make_sample.py; exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips \"*\""]
