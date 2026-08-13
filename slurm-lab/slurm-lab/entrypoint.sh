#!/bin/bash
set -e

# Munge key is generated ONCE by the munge-init service into a shared
# named volume, then every node copies it into its own /etc/munge --
# this mirrors the real-world pattern of generating one key on the
# controller and scp'ing it to every node (just over a docker volume
# instead of scp).
until [ -f /etc/munge_shared/munge.key ]; do
  echo "Waiting for shared munge key to be generated..."
  sleep 1
done
cp /etc/munge_shared/munge.key /etc/munge/munge.key
chown munge:munge /etc/munge/munge.key
chmod 400 /etc/munge/munge.key

# Munge must be running before any slurm daemon will authenticate
gosu munge /usr/sbin/munged --force &
sleep 2

case "$ROLE" in
  controller)
    echo "Starting slurm_exporter sidecar on :9092..."
    python3 /usr/local/bin/slurm_exporter.py &
    echo "Starting slurmctld (controller)..."
    exec gosu slurm /usr/sbin/slurmctld -D
    ;;
  dbd)
    echo "Waiting for MySQL to be ready..."
    until mysqladmin ping -h "$DB_HOST" -u"$DB_USER" -p"$DB_PASS" --silent; do
      sleep 2
    done
    cp /etc/slurm/slurmdbd.conf.src /etc/slurm/slurmdbd.conf
    chown slurm:slurm /etc/slurm/slurmdbd.conf
    chmod 600 /etc/slurm/slurmdbd.conf
    echo "Starting slurmdbd (accounting)..."
    exec gosu slurm /usr/sbin/slurmdbd -D
    ;;
  compute)
    echo "Starting slurmd (compute node)..."
    exec /usr/sbin/slurmd -D
    ;;
  *)
    echo "Unknown ROLE: $ROLE (expected controller|dbd|compute)"
    exec sleep infinity
    ;;
esac
