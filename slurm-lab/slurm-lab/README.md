# Slurm Lab Kit — Real Multi-Container Slurm Cluster

A genuine Slurm cluster (controller + accounting DB + 2 compute nodes), running in Docker, so you can execute real `sinfo`/`sbatch`/`squeue`/`sacct` commands and see real config files and real output — the same commands and files from the bare-metal build guides, just running on containers instead of physical/virtual hosts.

**Requires:** Docker + Docker Compose v2 (the `depends_on: condition:` syntax needs Compose v2 — check with `docker compose version`). Needs internet access to pull the base Ubuntu image and Slurm packages — run this on your laptop, a VM, or a cloud sandbox, not in a fully offline environment.

**Honesty check:** I wrote and validated this config's YAML/JSON/Python syntax (docker-compose, Prometheus rules, Grafana dashboard, all three exporter scripts all parse/compile cleanly), but I could not actually run `docker compose up` end-to-end myself — the sandbox I'm working in has no network access to pull packages or images, and has no GPU hardware. Treat this as a strong, structurally-verified starting point, not a guaranteed zero-error first run. If something breaks, check `docker compose logs <service>` and I'm happy to debug it with you. The GPU metrics in this kit are entirely simulated (see Section 9) — there is no real GPU anywhere in this setup.

---

## 1. Build and start the cluster

```bash
cd slurm-lab
docker compose up -d --build
```

This will, in order:
1. Build the shared image (Ubuntu 22.04 + Slurm + Munge)
2. Run `munge-init` once to generate a shared auth key
3. Start MySQL (accounting backend)
4. Start `slurmdbd` (accounting daemon)
5. Start `slurmctld` (the controller)
6. Start `c1` and `c2` (the two compute nodes)

Give it 20–30 seconds after `up` returns for all daemons to finish registering.

## 2. Get a shell on the controller and look around

```bash
docker compose exec slurmctld bash
```

From here, every command below is real Slurm, talking to real daemons over the real Slurm protocol (just over a docker bridge network instead of a physical LAN):

```bash
# See the cluster's nodes and partitions -- this is the first command
# anyone runs on any Slurm cluster to sanity-check it's alive
sinfo

# Expected output shape:
# PARTITION AVAIL  TIMELIMIT  NODES  STATE NODELIST
# lab*         up   infinite      2   idle c1,c2

# Look at detailed per-node state
scontrol show node c1

# Look at the actual config the controller loaded
scontrol show config | head -30
cat /etc/slurm/slurm.conf
```

## 3. Submit real jobs

```bash
# Simplest possible job -- runs immediately, blocks until done
srun --nodes=1 hostname

# Submit the sample multi-node batch script (copy it in first)
docker cp scripts/sample_job.sh $(docker compose ps -q slurmctld):/tmp/sample_job.sh
docker compose exec slurmctld sbatch /tmp/sample_job.sh

# Watch it move through the queue
docker compose exec slurmctld squeue

# Once it finishes, check the output
docker compose exec slurmctld cat /tmp/lab_test_*.out
```

## 4. Pull real metrics via accounting

This is the part that answers "how do you get metrics of cluster jobs" directly — `sacct` queries the accounting DB (slurmdbd → MySQL) that's been recording every job since you started the stack:

```bash
# Every job that's run, with resource usage
docker compose exec slurmctld sacct --format=JobID,JobName,Partition,State,Elapsed,NodeList,MaxRSS,AllocCPUS

# Just today's jobs
docker compose exec slurmctld sacct --starttime=today

# Cluster-wide utilization snapshot
docker compose exec slurmctld sdiag
```

`sacct`'s output here is structurally identical to what you'd query on a 500-node production cluster — same fields, same accounting model. This is genuinely the mechanism used for chargeback/utilization reporting in the designs from earlier in this conversation.

## 5. Simulate a busier cluster (optional)

Submit a batch of jobs to see queueing/backfill behavior, since 2 tiny nodes will queue up fast:

```bash
for i in $(seq 1 10); do
  docker compose exec slurmctld sbatch --wrap="sleep 15" -n1
done
docker compose exec slurmctld squeue    # watch some run, some PENDING
```

## 6. Tear down

```bash
docker compose down -v   # -v also wipes the accounting DB and munge key volumes
```

---

## What this does and doesn't teach you

**Does:** real `slurm.conf` structure, real Munge auth wiring, real accounting flow (slurmdbd → MySQL → `sacct`), real scheduler commands and their actual output shape, real multi-node job behavior (backfill, queueing).

**Doesn't:** anything about the things that only show up at scale or on real hardware — NUMA/CPU pinning behavior, Lustre I/O characteristics, InfiniBand/RoCE fabric behavior, GPU/GRES scheduling (would need `--gpus all` passthrough and an nvidia-container-toolkit setup, not included here), or license-server integration. Those need either real hardware or a much heavier lab setup — this kit is for getting comfortable with Slurm's command surface and config model, not for capacity/performance testing.

## 7. Observability Stack (Prometheus + Grafana + Alertmanager)

The compose file now includes node health, Slurm metrics, license usage, and GPU metrics, feeding into Grafana with pre-built dashboards and alert rules already wired up.

```bash
docker compose up -d --build
# give it ~30-45s for everything to register, then:
```

- **Grafana**: http://localhost:3000 (login `admin`/`admin`, or anonymous viewer access is enabled) — the "Slurm Lab - Cluster / Slurm / License / GPU Overview" dashboard is pre-loaded, not something you build from scratch.
- **Prometheus**: http://localhost:9090 — check **Status → Targets** first thing to confirm all 8 scrape targets are `UP` before trusting any dashboard panel.
- **Alertmanager**: http://localhost:9095 — shows firing alerts. No real notification channel is wired up (no Slack/email), so alerts just sit visible in the UI — add `slack_configs`/`email_configs` to `observability/alertmanager.yml` for a real deployment.

### Important caveat on the node metrics

`node-exporter-slurmctld`, `-c1`, and `-c2` are all mounting the **same underlying host's** `/proc`/`/sys` (since this whole lab runs on one Docker host, not three physical machines) — so their CPU/memory numbers will look nearly identical to each other. That's a lab limitation, not a bug: on a real cluster, each node-exporter reports its own distinct hardware. Don't read anything into these three panels looking the same; do trust the Slurm, license, and GPU panels, which reflect real (or clearly-labeled simulated) per-service state, not shared host state.

### What's real vs. simulated here

| Metric source | Real or simulated? |
|---|---|
| Node CPU/memory/disk (node-exporter) | **Real** (but see caveat above — same underlying host) |
| Slurm nodes/jobs/queue (slurm_exporter) | **Real** — actually polls `sinfo`/`squeue` against the live controller |
| License seats used/total | **Simulated** — no real FlexLM server in this lab. Metric shape matches production. |
| GPU utilization/temp/memory/XID errors | **Simulated** — no real GPU in this lab. Metric names match real DCGM output exactly, so panels/alerts transfer unchanged. |

---

## 8. License Metrics — From Simulated to Real

`exporters/license_exporter.py` generates fluctuating fake usage for three example EDA-style license features. To point this at a **real** license server instead, replace it with something like:

```bash
#!/bin/bash
# real_license_exporter.sh -- run via cron every 30-60s, writes node_exporter
# textfile format (simplest path if you already run node_exporter)
lmstat -a -c 27000@your-license-server | \
  awk '/Users of/{print "license_seats_used{feature=\"" $3 "\"} " $6}' \
  > /var/lib/node_exporter/textfile_collector/licenses.prom
```

The dashboard panel and both license alert rules (`LicensePoolNearExhaustion`, `LicensePoolExhausted`) reference `license_seats_used`/`license_seats_total` by name — they'll work unchanged against real data, since that's the whole point of matching the metric shape now.

---

## 9. GPU — Real Installation Steps (For When You Have Actual Hardware)

Everything GPU-related in this lab is simulated because there's no GPU available to test against. Here's what actually installing and monitoring real GPUs looks like, so you have it ready:

### 9.1 Install NVIDIA drivers on the host
```bash
# Ubuntu example
sudo apt update
sudo apt install -y nvidia-driver-550   # or the latest recommended for your GPU generation
sudo reboot
nvidia-smi   # should show your GPU(s) after reboot
```

### 9.2 Install NVIDIA Container Toolkit (so Docker/Slurm can pass GPUs into containers/jobs)
```bash
curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey | sudo gpg --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg
curl -s -L https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list | \
  sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' | \
  sudo tee /etc/apt/sources.list.d/nvidia-container-toolkit.list
sudo apt update && sudo apt install -y nvidia-container-toolkit
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker
```

### 9.3 Verify Docker can see the GPU
```bash
docker run --rm --gpus all nvidia/cuda:12.4.0-base-ubuntu22.04 nvidia-smi
```

### 9.4 Add real GPU passthrough to a docker-compose service (replaces the gpu-sim-exporter pattern)
```yaml
  dcgm-exporter:
    image: nvcr.io/nvidia/k8s/dcgm-exporter:latest
    runtime: nvidia
    environment:
      NVIDIA_VISIBLE_DEVICES: all
    ports:
      - "9400:9400"
```
Then in `prometheus.yml`, swap the `gpu` job's target from `gpu-sim-exporter:9094` to `dcgm-exporter:9400` — **no other change needed**, since the metric names (`DCGM_FI_DEV_GPU_UTIL`, etc.) are identical to what the simulator already produces.

### 9.5 Slurm GRES config for real GPU nodes
```ini
# /etc/slurm/gres.conf
NodeName=gpunode01 Name=gpu Type=a100 File=/dev/nvidia0,/dev/nvidia1

# /etc/slurm/slurm.conf
NodeName=gpunode01 CPUs=64 RealMemory=512000 Gres=gpu:a100:2 State=UNKNOWN
PartitionName=gpu Nodes=gpunode01 State=UP
```
```bash
# Submitting a job that needs GPUs
sbatch --gres=gpu:1 my_gpu_job.sh
```

### 9.6 Real GPU alerting — same rules, real data
The `gpu_alerts` group in `observability/prometheus/alert_rules.yml` (high temp, XID errors, memory pressure) needs **zero changes** once you swap the simulator for real `dcgm-exporter` — that's the entire point of matching the metric names now rather than inventing lab-only names.

---

## 10. Full Stack Port Reference

| Service | Port | What it's for |
|---|---|---|
| Grafana | 3000 | Dashboards |
| Prometheus | 9090 | Metrics/targets/query UI |
| Alertmanager | 9095 (mapped from internal 9093) | Firing alerts |
| slurm_exporter (sidecar in slurmctld) | 9092 | Real Slurm metrics |
| license-exporter | 9093 | Simulated license usage |
| gpu-sim-exporter | 9094 | Simulated GPU metrics |
| node-exporter (×3) | 9100 (internal) | Host-level metrics |

## Natural Next Step Once Comfortable Here

Everything in this kit runs on one Docker host, so it teaches config structure, command syntax, and dashboard/alert wiring — not real multi-node network behavior, real GPU behavior, or real license-server behavior. The concrete next step is testing against **one** piece of real hardware at a time:
1. Point the license job at a real FlexLM/RLM server if you have test access to one — smallest lift, immediate payoff.
2. If/when a GPU box is available, follow Section 9 to swap `gpu-sim-exporter` for real `dcgm-exporter` — the dashboard and alerts need zero changes.
3. Move `c1`/`c2` onto separate actual VMs (even just two cheap cloud instances) once you want to see real network-topology effects — the `slurm.conf` node definitions barely change, just the `NodeAddr` values.

