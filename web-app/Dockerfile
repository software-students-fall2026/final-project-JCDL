FROM python:3.12-slim

WORKDIR /app

# Install only what the lock file names, so every build gets the same versions.
COPY Pipfile Pipfile.lock ./
RUN pip install --no-cache-dir pipenv==2026.9.1 \
    && pipenv install --system --deploy

COPY app ./app
COPY static ./static

# Do not run as root.
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000

# Browsers hold idle connections open. Without threads, two of them block everyone.
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "--threads", "32", "--access-logfile", "-", "app:create_app()"]
