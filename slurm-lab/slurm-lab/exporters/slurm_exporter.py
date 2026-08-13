#!/usr/bin/env python3
"""
slurm_exporter.py -- runs inside the slurmctld container as a sidecar.
Polls real Slurm commands (sinfo, squeue, sacct) and exposes the results
as Prometheus metrics on :9092/metrics.

This is a deliberately simple, dependency-light exporter for the lab kit.
For a production cluster, prefer a maintained exporter (e.g.
prometheus-slurm-exporter) -- this one exists so the lab kit has zero
extra network dependencies at container-build time.
"""
import subprocess
import time
from prometheus_client import start_http_server, Gauge

# --- Metrics ---
nodes_total = Gauge('slurm_nodes_total', 'Total nodes known to Slurm', ['state'])
jobs_by_state = Gauge('slurm_jobs_total', 'Jobs by state', ['state'])
queue_pending = Gauge('slurm_queue_pending_jobs', 'Jobs currently pending in queue')
partition_cpus_alloc = Gauge('slurm_partition_cpus_allocated', 'Allocated CPUs per partition', ['partition'])
partition_cpus_idle = Gauge('slurm_partition_cpus_idle', 'Idle CPUs per partition', ['partition'])
scrape_errors = Gauge('slurm_exporter_scrape_errors_total', 'Count of failed scrape attempts')

_error_count = 0


def run(cmd):
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        return out.stdout
    except Exception:
        return ""


def poll_nodes():
    # sinfo -N -h -o "%N %t"  -> node name, state
    out = run(["sinfo", "-N", "-h", "-o", "%t"])
    counts = {}
    for line in out.strip().splitlines():
        state = line.strip() or "unknown"
        counts[state] = counts.get(state, 0) + 1
    for state, count in counts.items():
        nodes_total.labels(state=state).set(count)


def poll_jobs():
    # squeue -h -o "%T" -> job state per job (R, PD, CG, etc.)
    out = run(["squeue", "-h", "-o", "%T"])
    counts = {}
    for line in out.strip().splitlines():
        state = line.strip() or "unknown"
        counts[state] = counts.get(state, 0) + 1
    for state, count in counts.items():
        jobs_by_state.labels(state=state).set(count)
    queue_pending.set(counts.get("PENDING", 0))


def poll_partitions():
    # sinfo -h -o "%P %C" -> partition, "alloc/idle/other/total"
    out = run(["sinfo", "-h", "-o", "%P %C"])
    for line in out.strip().splitlines():
        parts = line.split()
        if len(parts) != 2:
            continue
        pname = parts[0].rstrip('*')
        try:
            alloc, idle, other, total = map(int, parts[1].split('/'))
            partition_cpus_alloc.labels(partition=pname).set(alloc)
            partition_cpus_idle.labels(partition=pname).set(idle)
        except ValueError:
            continue


def main():
    start_http_server(9092)
    print("slurm_exporter listening on :9092/metrics")
    while True:
        global _error_count
        try:
            poll_nodes()
            poll_jobs()
            poll_partitions()
        except Exception as e:
            _error_count += 1
            scrape_errors.set(_error_count)
            print(f"scrape error: {e}")
        time.sleep(15)


if __name__ == "__main__":
    main()
