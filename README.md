# CrashProof Job Queue

Submit a job, a worker processes it, and if that worker dies, another one finishes it.

**Live API and dashboard:** http://20.24.65.188:8000

## Architecture

```mermaid
flowchart TD
 U[Browser or curl] -->|POST /jobs, GET /jobs/id| A[API and dashboard on VM A]
 A --> R[(Redis on VM A: queue, status, results)]
 R --> W1[1 worker on VM A]
 R -->|private network| W2[2 workers on VM B]
```

Changes from the suggested design: two VMs instead of three to save credit (VM A also runs one worker), and results are stored in Redis so both VMs can share them.

## A job's life
1. `POST /jobs` saves `job:ID` (HSET) and adds the ID to the `jobs` stream (XADD).
2. A worker takes it with XREADGROUP and marks it `running`.
3. It saves the thumbnail in `thumb:ID` (SET), marks it `done` and confirms with XACK.

I chose Redis Streams because consumer groups remember which jobs are taken but not yet confirmed.

## How a crashed worker's job is recovered
An unconfirmed job stays in the stream's pending list. A busy worker refreshes it every 10s (XCLAIM). If there is no refresh for 30s, the next free worker takes it over (XAUTOCLAIM). systemd restarts the crashed worker.

## At-least-once, not exactly-once
Every job is run **at least once**: it stays pending until confirmed. It is **not exactly-once**, because a worker can finish the work and die before confirming, so the job runs again. This is safe here: finished jobs are skipped, and a rerun overwrites the same `thumb:ID` key, so there is still one result.

## Retries and dead list
A failed job is retried after 30s. After 3 attempts it moves to the `dead` list.

## Curve ball: 3-minute jobs
The heartbeat keeps a slow job claimed, without raising the 30s timeout. A crashed worker stops sending it. Tested: a 180s job finished with 1 attempt.

## Load test (500 jobs, `bench.py`)
| Workers | Time | Jobs per minute |
|---|---|---|
| 1 | 21.2s | about 1,415 |
| 3 | 9.1s | about 3,297 |

About 2.3x faster, not 3x, likely because VM A also runs Redis, the API (which serves the test image) and a worker on 2 vCPUs. The script queues jobs directly into Redis in one batch.

## How to run
1. On both VMs: install `python3-venv` and `git`, clone this repo, create `.venv` and run `pip install -r requirements.txt`.
2. On VM A: install `redis-server`, bind it to 127.0.0.1 and the private IP, and set `requirepass` and `appendonly yes`.
3. Create `~/redis.env` with `REDIS_PASSWORD` (on VM B also `REDIS_HOST`).
4. Copy the files in `deploy/` to `/etc/systemd/system/`, then enable `api` and `worker@1` on VM A, and `worker@1` and `worker@2` on VM B.

## Limitations
- VM A is a single point of failure. If it goes down, everything stops until it is back.
- Redis saves to disk every second, so a power cut could lose about a second of writes.
- No login or HTTPS, so anyone can submit jobs.

## AI use
Claude helped plan and draft the code.
