FROM python:3.12-slim

WORKDIR /app

# Install only what the lock file names, so every build gets the same versions.
COPY Pipfile Pipfile.lock ./
RUN pip install --no-cache-dir pipenv==2026.9.1 \
    && pipenv install --system --deploy

COPY engine ./engine
COPY expeditions ./expeditions
COPY genes ./genes

# Do not run as root.
RUN useradd --create-home appuser
USER appuser

CMD ["python", "-m", "engine"]
