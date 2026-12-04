FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
RUN pip install --no-cache-dir "fastapi==0.115.12" uvicorn kubernetes pydantic "prometheus-client==0.26.0"
COPY --chown=10001:10001 main.py index.html metrics.py sensor_simulator.py worker.py /app/

USER 10001:10001
EXPOSE 8080
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
