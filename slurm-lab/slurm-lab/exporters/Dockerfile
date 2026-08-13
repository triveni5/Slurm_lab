FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY license_exporter.py gpu_sim_exporter.py ./

# ROLE selects which exporter this container runs -- set via docker-compose environment
CMD ["/bin/sh", "-c", "python /app/${ROLE}.py"]
