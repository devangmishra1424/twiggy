FROM python:3.13-slim
WORKDIR /srv

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app app
COPY data data

RUN useradd --system twiggy
USER twiggy

# The host's proxy handles HTTPS, so trust its headers for the caller's address and scheme.
CMD exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips '*'
