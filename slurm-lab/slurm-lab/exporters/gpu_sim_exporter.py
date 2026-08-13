#!/usr/bin/env python3
"""
gpu_sim_exporter.py -- SIMULATED GPU metrics exporter.

There is NO real GPU involved anywhere in this lab kit. This exists
purely so you can build and test GPU dashboards/alerts before you have
real GPU hardware to point dcgm-exporter at. The metric names below
deliberately mirror real DCGM metric names (DCGM_FI_DEV_GPU_UTIL,
DCGM_FI_DEV_GPU_TEMP, DCGM_FI_DEV_FB_USED, DCGM_FI_DEV_XID_ERRORS) so
any Grafana panel or Prometheus alert rule you write against this will
work unmodified once you swap this exporter out for the real
dcgm-exporter container on real hardware -- see README section 5 for
the real installation steps.
"""
import random
import time
from prometheus_client import start_http_server, Gauge

gpu_util = Gauge('DCGM_FI_DEV_GPU_UTIL', 'GPU utilization percent (SIMULATED)', ['gpu', 'node'])
gpu_temp = Gauge('DCGM_FI_DEV_GPU_TEMP', 'GPU temperature C (SIMULATED)', ['gpu', 'node'])
gpu_mem_used = Gauge('DCGM_FI_DEV_FB_USED', 'GPU framebuffer memory used MiB (SIMULATED)', ['gpu', 'node'])
gpu_mem_total = Gauge('DCGM_FI_DEV_FB_TOTAL', 'GPU framebuffer memory total MiB (SIMULATED)', ['gpu', 'node'])
gpu_xid_errors = Gauge('DCGM_FI_DEV_XID_ERRORS', 'Cumulative XID error count (SIMULATED)', ['gpu', 'node'])

# Simulate a small GPU node with 4 GPUs -- adjust to taste
NODE = "gpu-sim01"
NUM_GPUS = 4
MEM_TOTAL_MIB = 81920  # e.g. an 80GB-class card

_util_state = {i: random.uniform(10, 40) for i in range(NUM_GPUS)}
_xid_count = {i: 0 for i in range(NUM_GPUS)}


def step():
    for i in range(NUM_GPUS):
        drift = random.uniform(-8, 10)
        _util_state[i] = max(0, min(100, _util_state[i] + drift))
        util = _util_state[i]
        temp = 35 + (util * 0.5) + random.uniform(-2, 2)  # idle-ish baseline + load-correlated heat
        mem_used = MEM_TOTAL_MIB * (util / 100) * random.uniform(0.7, 1.0)

        # Rare simulated XID error event, just so the alert has something to fire on occasionally
        if random.random() < 0.002:
            _xid_count[i] += 1

        gpu_util.labels(gpu=str(i), node=NODE).set(round(util, 1))
        gpu_temp.labels(gpu=str(i), node=NODE).set(round(temp, 1))
        gpu_mem_used.labels(gpu=str(i), node=NODE).set(round(mem_used))
        gpu_mem_total.labels(gpu=str(i), node=NODE).set(MEM_TOTAL_MIB)
        gpu_xid_errors.labels(gpu=str(i), node=NODE).set(_xid_count[i])


def main():
    start_http_server(9094)
    print("gpu_sim_exporter (SIMULATED -- no real GPU) listening on :9094/metrics")
    while True:
        step()
        time.sleep(10)


if __name__ == "__main__":
    main()
