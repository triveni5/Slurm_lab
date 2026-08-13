#!/usr/bin/env python3
"""
license_exporter.py -- SIMULATED license usage exporter.

There's no real FlexLM/RLM server in this lab, so this generates
plausible, fluctuating usage numbers for a couple of example license
features. The metric shape (license_seats_used / license_seats_total,
labeled by feature) is identical to what you'd get from a real exporter
parsing `lmstat -a` output -- so dashboards/alerts you build against
this will work unchanged against a real license server later.

Real-world equivalent (from the earlier design guide):
    lmstat -a -c 27000@license-server | \
      awk '/Users of/{print "license_seats_used{feature=\"" $3 "\"} " $6}'
"""
import random
import time
from prometheus_client import start_http_server, Gauge

seats_used = Gauge('license_seats_used', 'Concurrent license seats in use', ['feature'])
seats_total = Gauge('license_seats_total', 'Total license seats available', ['feature'])

# Example EDA-style license pool -- swap these for your real feature names
FEATURES = {
    "synopsys_vcs": 200,
    "cadence_xrun": 150,
    "ansys_mechanical": 50,
}

# Simple random-walk state per feature so usage looks realistic over time
_state = {name: total * 0.4 for name, total in FEATURES.items()}


def step():
    for name, total in FEATURES.items():
        drift = random.uniform(-0.08, 0.10) * total  # slight upward bias, like real daytime usage
        _state[name] = max(0, min(total, _state[name] + drift))
        seats_used.labels(feature=name).set(round(_state[name]))
        seats_total.labels(feature=name).set(total)


def main():
    start_http_server(9093)
    print("license_exporter (SIMULATED) listening on :9093/metrics")
    while True:
        step()
        time.sleep(10)


if __name__ == "__main__":
    main()
