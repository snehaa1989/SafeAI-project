# Official Python image pinned to a multi-platform manifest digest.
FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY backend/requirements.txt ./requirements.txt
RUN python -m pip install --no-cache-dir --require-hashes -r requirements.txt \
    && useradd --uid 10001 --create-home appuser
COPY backend/*.py ./backend/
COPY --chmod=0444 data/service-usage.json ./data/service-usage.json
# The unprivileged runtime user needs traversal access to the parent directory.
RUN chmod 0555 /app/data
USER appuser
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
