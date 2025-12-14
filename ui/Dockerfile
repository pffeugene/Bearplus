FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update \
  && apt-get install -y --no-install-recommends curl \
  && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY app.py /app/app.py

RUN useradd --create-home --uid 10001 appuser
USER 10001

EXPOSE 8501

CMD [
  "streamlit",
  "run",
  "/app/app.py",
  "--server.address=0.0.0.0",
  "--server.port=8501",
  "--server.headless=true",
  "--server.enableCORS=false",
  "--server.enableXsrfProtection=false"
]
