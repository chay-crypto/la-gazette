# Etape 1 : installation des dependances
FROM python:3.12-slim AS builder

WORKDIR /build

COPY requirements.txt .

RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt


# Etape 2 : image finale d'execution
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv

RUN groupadd --gid 10001 gazette \
    && useradd --uid 10001 --gid gazette --create-home gazette

COPY --chown=gazette:gazette . .

RUN mkdir -p /app/data \
    && chown gazette:gazette /app/data

USER gazette

CMD ["python", "--version"]