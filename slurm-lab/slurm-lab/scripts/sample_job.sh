#!/bin/bash
#SBATCH --job-name=lab_test
#SBATCH --nodes=2
#SBATCH --ntasks=2
#SBATCH --cpus-per-task=1
#SBATCH --time=00:02:00
#SBATCH --output=/tmp/lab_test_%j.out

echo "Job $SLURM_JOB_ID running on nodes: $SLURM_JOB_NODELIST"
srun hostname
srun sleep 20
echo "Done."
