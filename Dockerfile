# The web app. Only the finished files go into the image that runs.
FROM node:24-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web .
RUN npm run build

FROM python:3.13-slim
WORKDIR /srv

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app app
COPY data data
COPY --from=web /web/dist web/dist
# Compiled now, because the server's small CPU would need seconds for it at every start.
RUN python -m compileall -q app

RUN useradd --system twiggy
USER twiggy

# The host's proxy handles HTTPS, so trust its headers for the caller's address and scheme.
# Someone following an order keeps a connection open. A restart must not wait for that.
CMD exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers \
    --forwarded-allow-ips '*' --timeout-graceful-shutdown 5
