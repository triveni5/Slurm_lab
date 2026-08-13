FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive

# Core Slurm + Munge + accounting DB client + basic tools
RUN apt-get update && apt-get install -y \
    slurmctld slurmd slurmdbd slurm-client \
    munge libmunge2 libmunge-dev \
    mariadb-client gosu \
    python3 python3-pip \
    vim less net-tools iputils-ping \
    supervisor \
    && rm -rf /var/lib/apt/lists/* \
    && pip3 install --no-cache-dir prometheus_client==0.20.0

COPY exporters/slurm_exporter.py /usr/local/bin/slurm_exporter.py
RUN chmod +x /usr/local/bin/slurm_exporter.py

# Shared munge key and slurm configs get mounted in via docker-compose volumes
RUN mkdir -p /var/spool/slurmctld /var/spool/slurmd /var/log/slurm /run/munge \
    && chown -R slurm:slurm /var/spool/slurmctld /var/spool/slurmd /var/log/slurm \
    && chown munge:munge /run/munge \
    && chmod 0755 /run/munge

COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

ENTRYPOINT ["/entrypoint.sh"]
